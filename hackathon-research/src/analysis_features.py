"""Stage 6: what differentiates winners? (full-text universe, Horvitz-Thompson weighted)."""
import sys, os, json, gzip, numpy as np, pandas as pd, warnings
sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from common_analysis import *
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
ev, feat = load()
cl = pd.read_csv(f"{DATA}/cluster_assign.csv"); feat = feat.merge(cl, on="pid")
# built-with rarity (technology novelty proxy) from the detailed projects
bw = {}
for l in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(l)
    if p["detail_fetched"]: bw[p["pid"]] = [b.lower() for b in (p["built_with"] or [])]
from collections import Counter
freq = Counter(t for v in bw.values() for t in set(v)); nD = len(bw)
feat["tech_rarity"] = feat.pid.map(lambda k: np.mean([-np.log(freq[t] / nD) for t in bw[k]]) if bw.get(k) else np.nan)
feat["tech_n_rare"] = feat.pid.map(lambda k: sum(freq[t] <= 3 for t in bw[k]) if bw.get(k) else np.nan)
D = feat[feat.detail == 1].copy()
BIN = ["scope_narrow", "scope_broad", "specific_problem", "generic_problem", "has_persona", "agentic_impl", "agentic_tagline", "agent_washing", "persistent_memory", "human_in_loop",
       "real_api", "uses_sponsor_tech", "multimodal", "has_numeric_claims", "has_video", "has_repo", "has_live_demo", "user_facing_ui"]
BIN += [c for c in D.columns if c.startswith("tech_") and D[c].dtype != float and c not in ("tech_rarity", "tech_n_rare")] + [c for c in D.columns if c.startswith("dom_")]
BIN = [c for c in dict.fromkeys(BIN) if c in D.columns and D[c].notna().mean() > 0.9 and 0.02 < D[c].mean() < 0.98]
CONT = ["n_built_with", "n_tech_tags", "desc_words", "n_numeric_claims", "n_ext_apis", "n_sponsor_hits", "n_images", "team_size", "std_entities", "tech_rarity", "n_domains", "likes"]
CONT = [c for c in CONT if c in D.columns]
# within-event z-scores for continuous features (weighted by sampling weights so they reflect the full event)
D["w"] = np.where(D.any_badge == 1, 1.0, 1.0 / D.sampling_prob.fillna(1.0))
for c in CONT:
    D[c] = D[c].astype(float)
    def z(g):
        x = g[c]; ok = x.notna()
        if ok.sum() < 5: return pd.Series(np.nan, index=g.index)
        mu = np.average(x[ok], weights=g.w[ok]); sd = np.sqrt(np.average((x[ok] - mu) ** 2, weights=g.w[ok])) or 1
        return (x - mu) / sd
    D["z_" + c] = D.groupby("event", group_keys=False).apply(z)
    D["hi_" + c] = (D["z_" + c] > 0.67).astype(float).where(D["z_" + c].notna())  # top ~25% within event
_ll = np.log1p(D.desc_words.fillna(0)); D["z_loglen"] = (_ll - _ll.groupby(D.event).transform("mean")) / (_ll.groupby(D.event).transform("std").fillna(1) + 1e-9)
D.to_pickle(f"{DATA}/feat_detail.pkl")
out = []
# ---------- A. event-adjusted lift for each characteristic ----------
import itertools
for outcome, la, grp in itertools.product(["prize", "overall"], (True, False), [None, "finance", "agent"]):
    if True:
        U = universe(ev, D, outcome, grp, weighted=True, length_adjust=la)
        if U.m < 3: continue
        masks = {}
        for c in BIN: masks[c] = (U.df[c] == 1).to_numpy()
        for c in CONT:
            if f"hi_{c}" in U.df: masks[f"hi_{c}"] = (U.df[f"hi_{c}"] == 1).to_numpy()
        T = S.finalize(S.analyse(U, masks, seed=11, K=2000, B=1500)); T["outcome"] = outcome; T["population"] = grp or "all"; T["length_adjusted"] = la
        T["n_events_universe"] = U.m; T["n_winners_universe"] = float(U.W.sum()); out.append(T)
A = pd.concat(out); A.to_csv(f"{RES}/feature_lift.csv", index=False)
# ---------- B. event-FE logistic: within-event winner vs non-winner, with and without category control ----------
rows = []
for outcome in ["prize", "overall"]:
    for grp in [None, "finance", "agent"]:
        U = universe(ev, D, outcome, grp, weighted=True); d = U.df.copy(); yc = OUTCOMES[outcome][0]
        d["clus"] = d.cluster
        for c in BIN + ["z_" + x for x in CONT]:
            if c not in d or d[c].notna().mean() < .9: continue
            dd = d.dropna(subset=[c])
            lenx = [] if c in ("z_desc_words", "z_loglen") else ["z_loglen"]
            for model, xs, fe in [("event_FE", [c], None), ("event_FE+length", [c] + lenx, None), ("event_FE+category_FE+length", [c] + lenx, "clus")]:
                r_ = S.fe_logit(dd, yc, xs, extra_fe=fe)
                if r_ is None: continue
                r = r_.iloc[0].to_dict(); r.update(model=model, outcome=outcome, population=grp or "all"); rows.append(r)
B = pd.DataFrame(rows)
from statsmodels.stats.multitest import multipletests
for (o, p, m), g in B.groupby(["outcome", "population", "model"]): B.loc[g.index, "q_fdr"] = multipletests(g.p.fillna(1), method="fdr_bh")[1]
B.to_csv(f"{RES}/feature_assoc_fe.csv", index=False)
# ---------- C. technology vs problem-specificity: out-of-event predictive AUC ----------
TECHF = [c for c in D.columns if c.startswith("tech_") and c not in ("tech_rarity", "tech_n_rare")] + ["z_n_built_with", "z_tech_rarity", "z_n_ext_apis", "agentic_impl", "multimodal", "real_api"]
PROBF = ["specific_problem", "scope_narrow", "scope_broad", "has_persona", "z_std_entities", "z_n_domains", "generic_problem"] + [c for c in D.columns if c.startswith("dom_")]
ARTF = ["has_video", "has_repo", "has_live_demo", "z_n_images", "user_facing_ui", "z_desc_words", "has_numeric_claims", "z_n_numeric_claims", "z_team_size"]
SETS = {"description_length_only": ["z_loglen"], "technology": TECHF, "problem_space+specificity": PROBF, "demo_artifacts": ARTF, "technology+problem": TECHF + PROBF, "technology+problem+length": TECHF + PROBF + ["z_loglen"], "all_three": TECHF + PROBF + ARTF}
res = []
for outcome in ["prize"]:
    U = universe(ev, D, outcome, None, weighted=True); d = U.df.copy(); yc = OUTCOMES[outcome][0]
    evs = [e for e in d.event.unique() if 0 < d.loc[d.event == e, yc].sum() < (d.event == e).sum() and d.loc[d.event == e, yc].sum() >= 2]
    for name, cols in SETS.items():
        cols = [c for c in dict.fromkeys(cols) if c in d]; Xall = d[cols].astype(float).fillna(0.0); aucs = []; nw = []
        for e in evs:
            tr = ~d.event.eq(e); te = d.event.eq(e)
            clf = LogisticRegression(C=0.3, max_iter=500).fit(Xall[tr], d.loc[tr, yc], sample_weight=d.loc[tr, "w"])
            if d.loc[te, yc].nunique() < 2: continue
            aucs.append(roc_auc_score(d.loc[te, yc], clf.decision_function(Xall[te]), sample_weight=d.loc[te, "w"])); nw.append(d.loc[te, yc].sum())
        aucs, nw = np.array(aucs), np.array(nw)
        boot = [np.average(aucs[i], weights=nw[i]) for i in (np.random.default_rng(3).integers(0, len(aucs), (1000, len(aucs))))]
        res.append(dict(feature_set=name, n_features=len(cols), n_heldout_events=len(aucs), auc_weighted=float(np.average(aucs, weights=nw)), auc_median=float(np.median(aucs)), lo=float(np.percentile(boot, 2.5)), hi=float(np.percentile(boot, 97.5))))
C = pd.DataFrame(res); C.to_csv(f"{RES}/tech_vs_problem_auc.csv", index=False); print(C.round(3).to_string())
# ---------- D. meta-regression on judging criteria emphasis ----------
mr = []
U = universe(ev, D, "prize", None, weighted=True)
prof = pd.DataFrame([ev.loc[e, "criteria_profile"] for e in U.events], index=U.events)
prof = prof.apply(pd.to_numeric, errors="coerce"); has = np.array([bool(ev.loc[e, "has_criteria"]) for e in U.events])
for c in ["specific_problem", "scope_narrow", "persistent_memory", "agentic_impl", "real_api", "uses_sponsor_tech", "has_numeric_claims", "has_live_demo", "multimodal", "human_in_loop"]:
    if c not in U.df: continue
    lrr, v, use, a, n1 = S.event_effects(U, (U.df[c] == 1).to_numpy())
    for dim in ["innovation", "technical", "impact", "presentation", "sponsor_tech"]:
        X = prof[[dim]].to_numpy(float); X = np.where(has[:, None], X, np.nan) / 100.0
        r = S.meta_regression(lrr, v, X, [dim])
        if r is not None: r = r[r.term == dim].iloc[0].to_dict(); r.update(feature=c, moderator=dim); mr.append(r)
M = pd.DataFrame(mr); M.to_csv(f"{RES}/criteria_metaregression.csv", index=False)
print("done features", A.shape, B.shape, M.shape)
