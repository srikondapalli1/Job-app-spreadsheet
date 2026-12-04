"""Stage 5: clustering WITHIN each population (finance / agent), UMAP over everything, cluster lift tables, event concentration, trend.
Embedding space A = title + tagline (same information for winners and non-winners)."""
import sys, os, json, re, numpy as np, pandas as pd, warnings
sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from common_analysis import *
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.feature_extraction.text import TfidfVectorizer
KS = {"finance": int(os.environ.get("KF", 24)), "agent": int(os.environ.get("KA", 30))}
ev, feat = load()
keys = json.load(open(f"{DATA}/emb_listing_keys.json")); E = np.load(f"{DATA}/emb_listing.npy")
assert list(feat.pid) == keys, "feature rows and embeddings are misaligned"
tag = pd.read_csv(f"{DATA}/projects.csv", usecols=["tagline"]).tagline.fillna("")
texts = (feat.title.fillna("") + ". " + tag).tolist()
GENERIC = {"ai", "agent", "agents", "ai agent", "powered", "using", "based", "platform", "built", "app", "intelligent", "smart", "automated", "ai powered", "ai agents", "agentic", "real", "time", "real time", "autonomous", "multi", "multi agent"}
feat["cluster"] = ""; cl = []; stab = {}
for grp, K in KS.items():
    idx_g = np.where(feat.group == grp)[0]; Eg = E[idx_g]
    km = KMeans(K, n_init=10, random_state=0).fit(Eg); lab = km.labels_
    rng = np.random.default_rng(0); aris = []
    for s in range(5):
        sub = rng.choice(len(Eg), int(0.8 * len(Eg)), replace=False)
        k2 = KMeans(K, n_init=3, random_state=s + 1).fit(Eg[sub]); aris.append(adjusted_rand_score(lab[sub], k2.labels_))
    stab[grp] = [float(a) for a in aris]; print(grp, "n", len(idx_g), "K", K, "stability ARI", np.round(aris, 3))
    pre = grp[0].upper()
    feat.loc[feat.index[idx_g], "cluster"] = [f"{pre}{c:02d}" for c in lab]
    tf = TfidfVectorizer(stop_words="english", min_df=5, max_features=20000, ngram_range=(1, 2), sublinear_tf=True)
    X = tf.fit_transform([texts[i] for i in idx_g]); vocab = np.array(tf.get_feature_names_out())
    for c in range(K):
        loc = np.where(lab == c)[0]; ii = idx_g[loc]; cen = km.cluster_centers_[c]
        top = [t for t in vocab[np.asarray(X[loc].mean(0)).ravel().argsort()[::-1][:30]] if t not in GENERIC][:8]
        ex = ii[np.argsort(-(E[ii] @ cen / np.linalg.norm(cen)))[:5]]
        ec = feat.iloc[ii].event.value_counts()
        cl.append(dict(cluster=f"{pre}{c:02d}", group=grp, n=len(ii), n_events=int(len(ec)), top_event=ec.index[0], top_event_title=ev.loc[ec.index[0], "title"], top_event_share=float(ec.iloc[0] / len(ii)), terms=top,
                       exemplars=[dict(title=feat.title[i][:60], url=feat.url[i]) for i in ex]))
# ---- UMAP over all projects (colour by cluster/group/event in the app) ----
import umap
um = umap.UMAP(n_neighbors=30, min_dist=0.08, metric="cosine", random_state=42).fit_transform(E)
np.save(f"{DATA}/umap_listing.npy", um.astype(np.float32))
feat[["pid", "cluster"]].to_csv(f"{DATA}/cluster_assign.csv", index=False)
# ---- lift tables: population = the cluster's own group; complete listing data (weights = 1) ----
tables = []
for outcome in ["prize", "overall", "any_badge"]:
    for grp in ["finance", "agent"]:
        U = universe(ev, feat, outcome, grp)
        if U.m < 3: continue
        masks = {c["cluster"]: (U.df.cluster == c["cluster"]).to_numpy() for c in cl if c["group"] == grp}
        T = S.finalize(S.analyse(U, masks, seed=7)); T["outcome"] = outcome; T["population"] = grp
        T["n_events_universe"] = U.m; T["n_winners_universe"] = float(U.W.sum()); tables.append(T)
T = pd.concat(tables); T = T.rename(columns={"group": "cluster"}); T.to_csv(f"{RES}/cluster_lift.csv", index=False)
# ---- saturation trend: share of cluster among its group's projects, 2025 vs 2026 events ----
d = feat.merge(ev[["start"]], left_on="event", right_index=True); d["year"] = d.start.str[:4]
tr = []
import scipy.stats as sst
for c in cl:
    s = d[d.group == c["group"]]; a = s[s.year == "2025"]; b = s[s.year == "2026"]
    xa, xb, na, nb = (a.cluster == c["cluster"]).sum(), (b.cluster == c["cluster"]).sum(), len(a), len(b); pa, pb = xa / max(na, 1), xb / max(nb, 1); pp = (xa + xb) / max(na + nb, 1)
    z = (pb - pa) / np.sqrt(pp * (1 - pp) * (1 / max(na, 1) + 1 / max(nb, 1))) if 0 < pp < 1 else np.nan
    tr.append(dict(cluster=c["cluster"], population=c["group"], share_2025=pa, share_2026=pb, n_2025=int(na), n_2026=int(nb), z=z, p=2 * (1 - sst.norm.cdf(abs(z))) if np.isfinite(z) else np.nan))
pd.DataFrame(tr).to_csv(f"{RES}/cluster_trend.csv", index=False)
json.dump(dict(K=KS, stability_ari=stab, clusters=cl), open(f"{DATA}/clusters_auto.json", "w"), indent=1)
