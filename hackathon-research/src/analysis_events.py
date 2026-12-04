"""Stage 10: per-event comparison of characteristics (winners vs non-winners) and domain trends over time."""
import sys, os, json, numpy as np, pandas as pd, warnings
sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from common_analysis import *
ev, feat = load(); D = pd.read_pickle(f"{DATA}/feat_detail.pkl")
KEY = ["scope_narrow", "scope_broad", "specific_problem", "agentic_impl", "agent_washing", "persistent_memory", "human_in_loop", "real_api", "uses_sponsor_tech", "multimodal", "has_numeric_claims", "has_live_demo", "has_video", "user_facing_ui", "hi_n_built_with", "hi_tech_rarity", "hi_desc_words"]
D["w"] = np.where(D.any_badge == 1, 1.0, 1.0 / D.sampling_prob.fillna(1.0))
rows = []
for e, g in D.groupby("event"):
    if ev.loc[e, "outcome_status"] != "results_marked": continue
    win = g[g.prize == 1]; non = g[g.any_badge == 0]
    if len(win) < 2 or len(non) < 5: continue
    for k in KEY:
        if k not in g or g[k].notna().mean() < .8: continue
        a = np.average(win[k].fillna(0), weights=win.w); b = np.average(non[k].fillna(0), weights=non.w)
        # Haldane-smoothed log odds ratio (descriptive; per-event n is small)
        nw, nn = len(win), non.w.sum()
        lo = np.log(((a * nw + .5) / ((1 - a) * nw + .5)) / ((b * nn + .5) / ((1 - b) * nn + .5)))
        rows.append(dict(event=e, title=ev.loc[e, "title"], group=ev.loc[e, "group"], feature=k, win_prev=a, nonwin_prev=b, n_win=len(win), n_non_est=float(nn), n_non_sampled=len(non), log_or=lo))
EC = pd.DataFrame(rows); EC.to_csv(f"{RES}/event_compare.csv", index=False)
# domain trends over time using listing-level tags (complete): share per half-year x group
d = feat.merge(ev[["start"]], left_on="event", right_index=True)
d["period"] = d.start.str[:4] + np.where(d.start.str[5:7].astype(int) <= 6, "H1", "H2")
ld = [c for c in d.columns if c.startswith("ldom_")]
tr = d.groupby(["group", "period"])[ld].mean().reset_index().melt(id_vars=["group", "period"], var_name="domain", value_name="share")
n = d.groupby(["group", "period"]).size().rename("n").reset_index(); tr = tr.merge(n, on=["group", "period"]); tr["domain"] = tr.domain.str[5:]
tr.to_csv(f"{RES}/domain_trend.csv", index=False)
print(EC.groupby("feature").agg(events=("event", "nunique"), mean_log_or=("log_or", "mean"), frac_pos=("log_or", lambda x: (x > 0).mean())).round(2).to_string())
