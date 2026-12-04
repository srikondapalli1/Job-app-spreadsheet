"""Event-specific opportunity analyzer.
usage: python src/analyzer.py analyzer_configs/<config>.json
Config fields: name, theme (free text), sponsors [..], sponsor_domains {sponsor: [domain tags]}, criteria [{name, weight}] (only if the event PUBLISHES them),
               tracks [..], hours (hacking time), group ('finance'|'agent'|None), top_k_events.
Every statement in the output carries its evidence: counts, events, project links, CI-labelled lifts, or registry entries."""
import sys, os, json, re, gzip, numpy as np, pandas as pd, warnings
sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from common_analysis import *
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
cfg = json.load(open(sys.argv[1])); OUT = os.path.join(os.path.dirname(DATA), "analyzer_out"); name = re.sub(r"\W+", "_", cfg["name"]).lower()
ev, feat = load(); D = pd.read_pickle(f"{DATA}/feat_detail.pkl"); CA = pd.read_csv(f"{DATA}/cluster_assign.csv"); feat = feat.drop(columns=["cluster"], errors="ignore").merge(CA, on="pid")
feat["title"] = feat.title.fillna("").str.replace("|", "/", regex=False).str.replace("\n", " ", regex=False); ev["title"] = ev.title.str.replace("|", "/", regex=False)
names = json.load(open(f"{DATA}/cluster_names.json")) if os.path.exists(f"{DATA}/cluster_names.json") else {}
auto = {c["cluster"]: c for c in json.load(open(f"{DATA}/clusters_auto.json"))["clusters"]}
cname = lambda c: names.get(str(c)) or ", ".join(auto[c]["terms"][:4])
os.makedirs(OUT, exist_ok=True)
lift = pd.read_csv(f"{RES}/cluster_lift.csv"); trend = pd.read_csv(f"{RES}/cluster_trend.csv"); opp = json.load(open(f"{RES}/opportunities.json"))
L = []; J = {"config": cfg}
def h(t): L.append(f"\n## {t}\n")
# ---------- 1. similar historical events ----------
marked = ev[(ev.outcome_status == "results_marked")].copy()
def evtext(r): return " ".join([str(r.title), str(r.overview or ""), str(r.requirements or ""), " ".join(p["name"] for p in r.prizes)])
tf = TfidfVectorizer(stop_words="english", max_features=20000, ngram_range=(1, 2), sublinear_tf=True)
Xe = tf.fit_transform([evtext(r) for r in marked.itertuples()]); q = tf.transform([cfg["theme"] + " " + " ".join(cfg.get("sponsors", []))])
theme_sim = cosine_similarity(q, Xe).ravel()
toks = json.load(open(f"{DATA}/event_sponsor_tokens.json")); cs = {s.lower() for s in cfg.get("sponsors", [])}
def jac(e):
    t = set(toks.get(e, [])); c = {x for s in cs for x in s.split()} | cs
    return len({x for x in t if any(x in y or y in x for y in c)}) / max(1, len(cs))
spons_sim = np.array([min(1.0, jac(e)) for e in marked.index])
def dur(e): 
    a, b = ev.loc[e, "start"], ev.loc[e, "end"]
    return (pd.Timestamp(b) - pd.Timestamp(a)).days + 1 if a and b else np.nan
marked["days"] = [dur(e) for e in marked.index]; want_days = 1 if cfg.get("hours", 24) <= 12 else 2 if cfg.get("hours", 24) <= 48 else 14
dur_sim = np.array([1.0 if d == want_days else 0.5 if (pd.notna(d) and abs(d - want_days) <= 1) else 0.0 for d in marked.days])
grp_sim = np.array([1.0 if (cfg.get("group") is None or g == cfg["group"]) else 0.3 for g in marked.group])
crit = {c["name"].lower(): c["weight"] for c in cfg.get("criteria", [])}
sim = (0.40 * theme_sim / (theme_sim.max() or 1) + 0.25 * spons_sim + 0.15 * dur_sim + 0.20 * grp_sim)
marked["sim"] = sim; marked["theme_sim"] = theme_sim; marked["sponsor_sim"] = spons_sim
K = cfg.get("top_k_events", 15); top = marked.sort_values("sim", ascending=False).head(K)
h("1. Most similar historical events (similarity = 0.40 theme + 0.25 sponsor overlap + 0.15 duration + 0.20 population)")
L.append("| event | group | days | listed | prize winners | sim | theme | sponsor |\n|---|---|---|---|---|---|---|---|")
for e, r in top.iterrows(): L.append(f"| [{r.title[:55]}]({r.url}) | {r.group} | {r.days:.0f} | {int(r.n_listed)} | {int(r.n_prize_winners)} | {r.sim:.2f} | {r.theme_sim:.2f} | {r.sponsor_sim:.2f} |")
J["similar_events"] = [dict(event=e, title=r.title, url=r.url, sim=float(r.sim)) for e, r in top.iterrows()]
sim_events = list(top.index); wts = top.sim / top.sim.sum()
if not crit: L.append("\n_This event publishes no judging criteria, so criteria similarity is not used._")
# ---------- 2. what has repeatedly been attempted ----------
h("2. What has repeatedly been attempted (listing-level clusters, similar events weighted by similarity)")
f = feat[feat.event.isin(sim_events)].copy(); f["wt"] = f.event.map(wts) / f.groupby("event").event.transform("count")
share_sim = f.groupby("cluster").wt.sum(); share_all = feat.groupby("cluster").size() / len(feat)
tab = pd.DataFrame({"share_similar": share_sim, "share_all": share_all}).fillna(0)
tab["n_similar"] = f.groupby("cluster").size().reindex(tab.index).fillna(0).astype(int)
tab["rel"] = tab.share_similar / tab.share_all
P_ = lift[lift.outcome == "prize"].set_index("cluster")
tr = trend.set_index("cluster")
L.append("| cluster | n in similar events | share (similar vs all) | prize winners O / expected E | lift (95% CI) | evidence | share 2025→2026 |\n|---|---|---|---|---|---|---|")
for c, r in tab.sort_values("share_similar", ascending=False).head(12).iterrows():
    p = P_.loc[c]; t = tr.loc[c] if c in tr.index else None
    L.append(f"| {c} {cname(c)[:48]} | {r.n_similar} | {r.share_similar*100:.1f}% vs {r.share_all*100:.1f}% | {p.O:.0f} / {p.E:.1f} | {p.SIR:.2f} ({p.ci_lo:.2f}-{p.ci_hi:.2f}) | {p.evidence} | " + (f"{t.share_2025*100:.1f}% → {t.share_2026*100:.1f}%" if t is not None and pd.notna(t.share_2025) else "n/a") + " |")
J["clusters_similar"] = tab.sort_values("share_similar", ascending=False).head(12).reset_index().to_dict("records")
# ---------- 3. what has repeatedly won ----------
h("3. What has repeatedly won in the similar events (prize winners; links go to the Devpost projects)")
W = feat[feat.event.isin(sim_events) & (feat.prize == 1)].sort_values("tier", ascending=False)
L.append("| project | event | tier | cluster |\n|---|---|---|---|")
for r in W.head(40).itertuples(): L.append(f"| [{r.title[:50]}]({r.url}) | {ev.loc[r.event,'title'][:40]} | {'placement' if r.tier==3 else 'named prize'} | {r.cluster} {cname(r.cluster)[:30]} |")
wc = W.groupby("cluster").size().sort_values(ascending=False).head(6)
L.append("\nWinning clusters in the similar set: " + "; ".join(f"{c} {cname(c)[:35]} ({n})" for c, n in wc.items()))
J["winners_similar"] = [dict(title=r.title, url=r.url, event=r.event, tier=int(r.tier), cluster=str(r.cluster)) for r in W.itertuples()]
# ---------- 4. saturation ----------
h("4. Approaches that look saturated")
med = tab.share_all.median(); sat = []
for c, r in tab.iterrows():
    t = trend[(trend.cluster == c)]; z = t.z.mean(); up = t.share_2026.mean() > t.share_2025.mean()
    if r.share_all >= 2 * med and (r.rel >= 1.2) and P_.loc[c].SIR < 1.1: sat.append((c, r.share_all, r.rel, P_.loc[c].SIR, P_.loc[c].ci_lo, P_.loc[c].ci_hi, up))
L.append("Clusters with >=2× the median share overall, over-represented in similar events, and no evidence of an above-chance win rate:\n")
for c, sh, rel, s, lo, hi, up in sorted(sat, key=lambda x: -x[1])[:10]: L.append(f"- {c} **{cname(c)}**: {sh*100:.1f}% of all projects, {rel:.1f}× over-represented in similar events, lift {s:.2f} ({lo:.2f}–{hi:.2f}); share {'rising' if up else 'flat/falling'} 2025→2026")
J["saturated"] = [dict(cluster=str(c), share=float(sh), lift=float(s)) for c, sh, rel, s, lo, hi, up in sat]
# ---------- 5. sponsor alignment ----------
h("5. Sponsor technology in the corpus (full-text projects; lift is computed within event x description-length strata)")
txt = {}
for l in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(l)
    if p["detail_fetched"]: txt[p["pid"]] = (" ".join(p["built_with"] or []) + " " + p["title"] + " " + (p["tagline"] or "") + " " + (p["description"] or "")[:8000]).lower()
D["w"] = np.where(D.any_badge == 1, 1.0, 1.0 / D.sampling_prob.fillna(1.0))
U = universe(ev, D, "prize", None, weighted=True, length_adjust=True)
SP = cfg.get("sponsor_aliases", {s: [s.lower()] for s in cfg.get("sponsors", [])}); masks = {}
for s, al in SP.items():
    masks[s] = np.array([any(re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", txt.get(k, "")) for a in al) for k in U.df.pid])
T = S.finalize(S.analyse(U, masks, seed=4, K=2000, B=1000))
L.append("| sponsor tech | projects mentioning (sampled rows) | est. in corpus | prize winners O / E | lift (95% CI) | evidence |\n|---|---|---|---|---|---|")
for r in T.itertuples(): L.append(f"| {r.group} | {r.n_rows} | {r.n_eligible:.0f} | {r.O:.0f} / {r.E:.1f} | " + (f"{r.SIR:.2f} ({r.ci_lo:.2f}-{r.ci_hi:.2f})" if pd.notna(getattr(r, 'SIR', np.nan)) else "n/a") + f" | {getattr(r, 'evidence', 'no_data')} |")
J["sponsor_tech"] = T.fillna("").to_dict("records")
L.append("\nSponsor-aligned domain density (listing-level, per 1000 projects) - low density with a plausible sponsor link is only a lead, not a recommendation:\n")
for s, doms in cfg.get("sponsor_domains", {}).items():
    dens = {d: 1000 * feat[f"ldom_{d}"].mean() for d in doms if f"ldom_{d}" in feat}
    L.append(f"- {s}: " + ", ".join(f"{d} {v:.0f}/1000" for d, v in dens.items()))
# ---------- 6. feasibility from winners' build footprint ----------
h("6. What winners actually built in comparable time (full-text prize winners vs others in events of the same length class)")
same = [e for e in marked.index if pd.notna(marked.loc[e, "days"]) and (marked.loc[e, "days"] <= 1 if want_days == 1 else marked.loc[e, "days"] <= 3)]
Ds = D[D.event.isin(same)]; wn, ot = Ds[Ds.prize == 1], Ds[Ds.any_badge == 0]
L.append(f"Events of comparable length: {len(same)}; prize-winner projects with full text: {len(wn)}; others sampled: {len(ot)}\n")
L.append("| metric | winners (median) | others (median) |\n|---|---|---|")
for k in ["n_built_with", "n_tech_tags", "desc_words", "n_ext_apis", "n_images"]: L.append(f"| {k} | {wn[k].median():.0f} | {ot[k].median():.0f} |")
for k in ["has_live_demo", "has_video", "has_repo", "agentic_impl", "persistent_memory", "real_api", "uses_sponsor_tech", "specific_problem"]: L.append(f"| share with {k} | {wn[k].mean()*100:.0f}% | {ot[k].mean()*100:.0f}% |")
# ---------- 7. opportunities ranked by explicit rules ----------
h("7. Opportunity areas: four separate dimensions (nothing blended) + explicit rule")
L.append("| opportunity | market gap (0-3) | hackathon gap | projects touching / 1000 | feasibility (0-3) | judging fit | rule |\n|---|---|---|---|---|---|---|")
rows = []
for o in opp:
    if o["id"].startswith("cmp_"): continue
    ks = [k.lower() for k in (o.get("sponsor_keywords") or [])]; fit_s = [s for s in cfg.get("sponsors", []) if any(k in s.lower() or s.lower() in k for k in ks)]
    fit_t = [t for t in (o.get("tracks") or []) if t in cfg.get("tracks", [])]
    fit = len(fit_s) + 2 * len(fit_t)
    gap_ok = str(o["hackathon_gap"]).startswith(("none", "sparse"))
    ok = (o["market_score"] or 0) >= 2 and gap_ok and (o["feasibility_score"] or 0) >= 2 and fit >= 1
    why = [] if ok else ([f"market {o['market_score']}<2"] if (o['market_score'] or 0) < 2 else []) + ([] if gap_ok else [f"hackathon gap = {o['hackathon_gap']}"]) + ([f"feasibility {o['feasibility_score']}<2"] if (o['feasibility_score'] or 0) < 2 else []) + ([] if fit >= 1 else ["no sponsor/track fit"])
    rows.append((ok, o, fit_s, fit_t, why))
    L.append(f"| {o['title'][:60]} | {o['market_score']} | {o['hackathon_gap']} | {o['per_1000_listed']:.1f} | {o['feasibility_score']} | tracks: {', '.join(fit_t) or '-'}; sponsors: {', '.join(fit_s) or '-'} | " + ("**pursue-candidate**" if ok else "not now: " + "; ".join(why)) + " |")
J["opportunities"] = [dict(id=o["id"], pursue_candidate=ok, fit_sponsors=fs, fit_tracks=ft, blockers=why) for ok, o, fs, ft, why in rows]
L.append("\n_Rule: pursue-candidate = market gap >= 2 AND hackathon gap in {none, sparse} AND feasibility >= 2 AND fit >= 1 (sponsor match = 1 point each, track match = 2). These are screening rules, not predictions of winning; see docs/METHODOLOGY.md._")
L.append("\n### Evidence and caveats per opportunity\n")
for ok, o, fs, ft, why in rows:
    L.append(f"**{o['title']}** ({'pursue-candidate' if ok else 'not now'})")
    L.append(f"- Market evidence ({o['market_score']}/3): {o['market_note']}")
    L.append("- Sources: " + "; ".join(f"[{e['publisher']}, {e['date']}{'' if e.get('date_precision') == 'day' else ' (' + str(e.get('date_precision')) + ')'}]({e['url']}) - {e['source_type']}" for e in o["evidence"]))
    L.append(f"- Why the hackathon gap may exist (other than 'nobody thought of it'): {o['why_gap_may_exist']}")
    L.append(f"- Feasibility ({o['feasibility_score']}/3): {o['feasibility_note']}")
    L.append(f"- Closest existing projects (probe matches: {o['n_listing_matches']}, prize winners among them: {o['prize_winners']}): " + ("; ".join(f"[{x['title'][:40]}]({x['url']})" for x in (o.get('example_projects') or [])[:4]) or "none found") + "\n")
open(f"{OUT}/{name}.md", "w").write(f"# Analyzer report: {cfg['name']}\n" + "\n".join(L)); json.dump(J, open(f"{OUT}/{name}.json", "w"), default=str)
print("\n".join(L)[:6000])
