"""Package results into app/data/*.js (plain scripts that set window globals, so app/index.html also works from file://)."""
import sys, os, json, gzip, math, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common_analysis import *
APP = os.path.join(os.path.dirname(DATA), "app", "data"); os.makedirs(APP, exist_ok=True)
def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)): return None if not math.isfinite(o) else round(float(o), 4)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o
def dump(name, var, obj):
    s = json.dumps(clean(obj), ensure_ascii=False, separators=(",", ":")); open(f"{APP}/{name}.js", "w").write(f"window.{var}={s};"); print(name, round(len(s) / 1e6, 2), "MB")
def tab(path, **kw): return pd.read_csv(path, **kw)
def recs(df): return clean(json.loads(df.to_json(orient="records")))
ev, feat = load(); ev = ev.copy()
CA = pd.read_csv(f"{DATA}/cluster_assign.csv"); feat = feat.drop(columns=["cluster"], errors="ignore").merge(CA, on="pid", how="left")
umap = np.load(f"{DATA}/umap_listing.npy"); keys = json.load(open(f"{DATA}/emb_listing_keys.json")); assert list(feat.pid) == keys
names = json.load(open(f"{DATA}/cluster_names.json")); auto = json.load(open(f"{DATA}/clusters_auto.json"))
cl_ids = [c["cluster"] for c in auto["clusters"]]; ev_ids = list(ev.index)
# ---- projects map ----
code = np.where(feat.event_status != "results_marked", -1, np.where(feat.tier >= 3, 3, np.where(feat.tier == 2, 2, np.where(feat.tier == 1, 1, 0))))
tech = [c for c in feat.columns if c.startswith("techn_")]
dump("umap", "UMAP", dict(x=np.round(umap[:, 0], 2).tolist(), y=np.round(umap[:, 1], 2).tolist(), c=[cl_ids.index(c) for c in feat.cluster], e=[ev_ids.index(e) for e in feat.event], o=code.tolist(),
     p=[pid if d == 1 else "" for pid, d in zip(feat.pid, feat.detail.fillna(0))], g=(feat.group == "agent").astype(int).tolist(), d=feat.detail.fillna(0).astype(int).tolist(), t=[str(t)[:70] for t in feat.title], u=[u.replace("https://devpost.com/software/", "") for u in feat.url],
     tech_names=[t[6:] for t in tech], tech=[int(sum((1 << i) for i, t in enumerate(tech) if r[i] == 1)) for r in feat[tech].fillna(0).to_numpy()], cl_ids=cl_ids, cl_names=[names[c] for c in cl_ids], ev_ids=ev_ids, ev_titles=[ev.loc[e, "title"] for e in ev_ids]))
# ---- project drill-down (full-text subset) ----
flags = ["agentic_impl", "persistent_memory", "human_in_loop", "real_api", "multimodal", "specific_problem", "scope_narrow", "has_numeric_claims", "uses_sponsor_tech", "has_video", "has_repo", "has_live_demo"]
FD = feat.set_index("pid")[flags + ["n_built_with", "desc_words", "team_size", "likes", "target_user"]]
det = {}
for l in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(l)
    if not p["detail_fetched"]: continue
    f = FD.loc[p["pid"]]; awards = [a if isinstance(a, str) else a.get("award", str(a)) for a in (p.get("awards") or [])][:3]
    det[p["pid"]] = dict(tg=(p["tagline"] or "")[:140], aw=awards, bw=(p["built_with"] or [])[:12], d=(p["description"] or "")[:420].replace("\n", " "), f="".join(str(int(f[k])) if pd.notna(f[k]) else "-" for k in flags),
                         n=int(f.desc_words) if pd.notna(f.desc_words) else None, ts=int(f.team_size) if pd.notna(f.team_size) else None, sp=p.get("sampling_prob"))
dump("detail", "DET", dict(flags=flags, rows=det))
# ---- cluster table ----
L = tab(f"{RES}/cluster_lift.csv"); TR = tab(f"{RES}/cluster_trend.csv").set_index("cluster")
keep = ["O", "E", "SIR", "ci_lo", "ci_hi", "boot_lo", "boot_hi", "p_perm", "q_fdr", "loeo_min", "loeo_max", "loeo_worst_event", "top_event_share_of_O", "meta_rr", "meta_lo", "meta_hi", "I2", "frac_events_pos", "SIR_shrunk", "evidence", "n_eligible", "n_events", "n_events_with_win", "n_events_universe"]
clusters = []
for c in auto["clusters"]:
    r = dict(id=c["cluster"], name=names[c["cluster"]], group=c["group"], n=c["n"], n_events=c["n_events"], top_event=c["top_event_title"], top_event_share=c["top_event_share"], terms=c["terms"], exemplars=c["exemplars"])
    for o in ["prize", "overall", "any_badge"]:
        x = L[(L.cluster == c["cluster"]) & (L.outcome == o)]
        r[o] = recs(x[keep])[0] if len(x) else None
    if c["cluster"] in TR.index: r["trend"] = recs(TR.loc[[c["cluster"]]].reset_index()[["share_2025", "share_2026", "n_2025", "n_2026", "p"]])[0]
    clusters.append(r)
# ---- events ----
E = ev.reset_index(drop=True).copy()
E["n_sponsors"] = E.sponsors.map(lambda s: len(s) if isinstance(s, list) else 0); E["n_judges"] = E.judges.map(lambda s: len(s) if isinstance(s, list) else 0)
E["criteria_names"] = E.criteria.map(lambda s: [c["name"] for c in s] if isinstance(s, list) else [])
cols = ["slug", "title", "group", "url", "start", "end", "n_listed", "api_registrations", "n_badges", "n_prize_winners", "n_placement_winners", "n_overall_winners", "outcome_status", "prize_rate", "has_criteria", "has_criteria_weights", "criteria_profile", "criteria_names", "n_sponsors", "n_judges", "n_prizes_listed", "select_reason"]
EC = tab(f"{RES}/event_compare.csv")
evrows = recs(E[cols]); 
dump("tables", "TBL", dict(
    clusters=clusters, events=evrows, event_feat=recs(EC[["event", "feature", "log_or", "n_win", "n_non_est"]]),
    feature_lift=recs(tab(f"{RES}/feature_lift.csv").query("outcome=='prize'")[["group", "population", "length_adjusted", "n_rows", "n_eligible", "O", "E", "SIR", "ci_lo", "ci_hi", "boot_lo", "boot_hi", "p_perm", "q_fdr", "loeo_min", "loeo_max", "top_event_share_of_O", "meta_rr", "meta_lo", "meta_hi", "frac_events_pos", "evidence", "n_events_universe"]]),
    assoc=recs(tab(f"{RES}/feature_assoc_fe.csv").query("outcome=='prize'")[["term", "model", "population", "OR", "lo", "hi", "p", "q_fdr", "n_events", "n_winners"]]),
    combos_pre=recs(tab(f"{RES}/combos_prespecified.csv")), combos_grid=recs(tab(f"{RES}/combos_grid.csv").query("E>=3")[["population", "length_adjusted", "dom", "appr", "n_rows", "O", "E", "SIR", "ci_lo", "ci_hi", "boot_lo", "boot_hi", "q_fdr", "evidence", "share_A", "share_B", "corpus_share", "cooccur_ratio", "frac_events_pos", "top_event_share_of_O"]]),
    v1=recs(tab(f"{RES}/v1_replication.csv")), auc=recs(tab(f"{RES}/tech_vs_problem_auc.csv")), validation=recs(tab(f"{RES}/validation.csv")), selfcheck=recs(tab(f"{RES}/selfcheck.csv")),
    metareg=recs(tab(f"{RES}/criteria_metaregression.csv")), coverage=json.load(open(f"{DATA}/coverage.json")), stability=auto["stability_ari"],
    opportunities=json.load(open(f"{RES}/opportunities.json")), evidence=json.load(open(f"{DATA}/evidence.json")),
    analyzer_json=json.load(open(os.path.join(os.path.dirname(DATA), "analyzer_out", "agentic_finance_hack_2026_12_05.json"))),
    analyzer=open(os.path.join(os.path.dirname(DATA), "analyzer_out", "agentic_finance_hack_2026_12_05.md")).read()))

# ---- standalone page (artifact publishing uses app/index.src.html directly, which has no document skeleton) ----
src = open(os.path.join(os.path.dirname(APP), "index.src.html"), encoding="utf-8").read()
head, body = src.split('<div class="wrap">', 1)
open(os.path.join(os.path.dirname(APP), "index.html"), "w", encoding="utf-8").write('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n' + head + '</head><body>\n<div class="wrap">' + body + '</body></html>')
print("wrote app/index.html")
