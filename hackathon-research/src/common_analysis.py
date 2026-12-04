"""Shared loaders for analysis scripts."""
import sys, os, json, numpy as np, pandas as pd
import warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA
import stats as S
RES = f"{DATA}/results"; os.makedirs(RES, exist_ok=True)
def load():
    ev = pd.DataFrame(json.load(open(f"{DATA}/events.json"))).T
    for c in ["n_listed", "n_badges", "n_prize_winners", "n_placement_winners", "n_overall_winners"]: ev[c] = ev[c].astype(float)
    feat = pd.read_csv(f"{DATA}/features.csv.gz")
    return ev, feat
OUTCOMES = {"prize": ("prize", "n_prize_winners"), "overall": ("overall", "n_overall_winners"), "any_badge": ("any_badge", "n_badges")}
def universe(ev, feat, outcome, group=None, weighted=False, min_projects=10, length_adjust=False):
    ycol, wcol = OUTCOMES[outcome]
    e = ev[(ev.outcome_status == "results_marked") & (ev[wcol] >= 1) & (ev.n_listed >= min_projects)]
    if group in ("finance", "agent"): e = e[e.group == group]
    evt = pd.DataFrame({"N": e.n_listed.astype(float), "W": e[wcol].astype(float)})
    d = feat[feat.event.isin(evt.index)].copy()
    if weighted:
        d = d[d.detail == 1].copy(); d["w"] = np.where(d.any_badge == 1, 1.0, 1.0 / d.sampling_prob.fillna(1.0))
    else: d["w"] = 1.0
    if weighted and length_adjust:
        # Winners write longer pages than non-winners (about +0.3 SD of log length within event), and keyword tags fire more often in longer text.
        # Expected counts are therefore computed inside event x description-length tercile strata (HT-estimated stratum sizes, exact winner counts).
        d["bin"] = 0
        for e, g in d.groupby("event"):
            x = np.log1p(g.desc_words.fillna(0).to_numpy()); o = np.argsort(x); cw = np.cumsum(g.w.to_numpy()[o]) / g.w.sum()
            b = np.empty(len(g), int); b[o] = np.minimum((cw * 3 - 1e-9).astype(int), 2); d.loc[g.index, "bin"] = b
        d["stratum"] = d.event + "|" + d.bin.astype(str)
        st = d.groupby("stratum").agg(N=("w", "sum"), W=(ycol, "sum"), event=("event", "first"))
        st = st[st.W >= 0]; st["N"] = np.maximum(st.N, st.W)
        d = d.rename(columns={"event": "parent_event"}).rename(columns={"stratum": "event"})
        return S.Universe(d, st[["N", "W"]], ycol, parent=st["event"])
    return S.Universe(d, evt, ycol)
