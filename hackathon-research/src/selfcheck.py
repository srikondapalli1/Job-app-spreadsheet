"""Null calibration on the real data. Random masks that are independent of winning within an event must almost never be labelled 'supported'.
Scenarios:
  complete_listing        : all listed projects, weights 1 (the cluster analyses)
  fulltext_unadjusted     : sampled full-text projects, HT weights, expected counts per event
  fulltext_len_adjusted   : same, expected counts per event x description-length tercile
and, to demonstrate the confounder, a 'length-driven keyword' mask whose probability rises with page length (like real keyword tags do).
A correct method flags ~5% at the CI level and ~0% as 'supported'; the length-driven mask should inflate the UNADJUSTED version only."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common_analysis import *
ev, feat = load(); D = pd.read_pickle(f"{DATA}/feat_detail.pkl")
rng = np.random.default_rng(2026); rows = []
def run(U, label, n=400, lengthdriven=False):
    masks = {}
    words = U.df.desc_words.fillna(0).to_numpy() if "desc_words" in U.df else None
    for i in range(n):
        q = [0.02, 0.05, 0.1, 0.25][i % 4]
        if lengthdriven:
            lam = -np.log(1 - q) / max(np.median(words), 1) * 0.8   # keyword-hit probability grows with page length
            p = 1 - np.exp(-lam * words)
        else: p = np.full(len(U.df), q)
        masks[f"r{i}"] = rng.random(len(U.df)) < p
    T = S.finalize(S.analyse(U, masks, seed=int(rng.integers(1e9)), K=800, B=500))
    ok = T.E >= 3
    for fam, g in [("all", T), ("E>=3", T[ok])]:
        rows.append(dict(scenario=label, subset=fam, n_masks=len(g), pct_exact_CI_excludes_1=100 * ((g.ci_lo > 1) | (g.ci_hi < 1)).mean(), pct_perm_p_lt_05=100 * (g.p_perm < 0.05).mean(),
                         pct_supported=100 * (g.evidence == "supported").mean(), pct_directional=100 * (g.evidence == "directional").mean(), pct_fragile=100 * g.evidence.str.startswith("fragile").mean(), mean_SIR=g.SIR.mean()))
    print(label, "done", flush=True)
for outcome in ["prize"]:
    run(universe(ev, feat, outcome, None), "complete_listing (cluster-type analyses)")
    run(universe(ev, D, outcome, None, weighted=True), "fulltext_unadjusted, random masks")
    run(universe(ev, D, outcome, None, weighted=True, length_adjust=True), "fulltext_len_adjusted, random masks")
    run(universe(ev, D, outcome, None, weighted=True), "fulltext_unadjusted, LENGTH-DRIVEN masks", lengthdriven=True)
    run(universe(ev, D, outcome, None, weighted=True, length_adjust=True), "fulltext_len_adjusted, LENGTH-DRIVEN masks", lengthdriven=True)
R = pd.DataFrame(rows); R.to_csv(f"{RES}/selfcheck.csv", index=False); pd.set_option("display.width", 250); print(R.round(1).to_string())
