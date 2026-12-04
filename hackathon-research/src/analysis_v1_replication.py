"""Stage 8: replicate the v1 report's cluster findings under the v2 outcome definitions + LOEO. Directly answers 'does conditional payments still win?'"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common_analysis import *
ev, feat = load()
L = os.path.join(os.path.dirname(DATA), "legacy")
P = json.load(open(f"{L}/projects_tiered.json")); lab = json.load(open(f"{L}/clusters.json"))["labels"]; assert len(P) == len(lab)
v1 = pd.DataFrame({"url": [p["url"] for p in P], "event": [p["event"] for p in P], "v1_cluster": lab, "v1_tier": [p["tier"] for p in P]})
NAMES = {7: "Conditional payments & bookkeeping", 12: "Payment trust & verification (v1 C12)", 14: "Self-improving agents (v1 C14)", 3: "Quant research & trading (v1 C3)",
         9: "Treasury/fraud/audit evidence (v1 C9)", 18: "AI investment assistants (v1 C18)", 25: "Stablecoins (v1 C25)", 22: "Loan markets (v1 C22)", 2: "bunq consumer (v1 C2)", 16: "Consumer banking (v1 C16)"}
d = feat.merge(v1, on=["url", "event"], how="inner")
print("v1 projects matched in v2:", len(d), "of", len(v1))
rows = []
for outcome in ["any_badge", "prize", "overall"]:
    U = universe(ev, d, outcome, None)
    masks = {NAMES[c]: (U.df.v1_cluster == c).to_numpy() for c in NAMES}
    T = S.finalize(S.analyse(U, masks, seed=3, K=4000, B=3000)); T["outcome"] = outcome; rows.append(T)
R = pd.concat(rows); R.to_csv(f"{RES}/v1_replication.csv", index=False)
# v1's own definition for reference: tier>0 inside its 13 hand-picked events (credits counted as wins)
J = {'syndicate-by-maximor','paris-fintech-hackathon-2026','bunq-hackathon-7-0','lmaedgehackathon','mnee-eth','sdxucsd-agent-hackathon','finance-cybersecurity2026','gqhacks','fetch-ai-hackathon','merrimack-fidhacks-2026','north-carolina-fidhacks-2026','westlake-fidhacks-2026','scoop-ai-hackathon-beta'}
v = v1[v1.event.isin(J)].copy(); v["y"] = (v.v1_tier > 0).astype(int); v["w"] = 1.0
evt = v.groupby("event").y.agg(W="sum", N="count")
U = S.Universe(v, evt, "y"); T = S.finalize(S.analyse(U, {NAMES[c]: (U.df.v1_cluster == c).to_numpy() for c in NAMES}, seed=3, K=4000, B=3000)); T["outcome"] = "v1_definition"
R = pd.concat([T, R]); R.to_csv(f"{RES}/v1_replication.csv", index=False)
pd.set_option("display.width", 250)
print(R[["outcome", "group", "n_rows", "O", "E", "SIR", "ci_lo", "ci_hi", "boot_lo", "boot_hi", "loeo_min", "loeo_max", "loeo_worst_event", "top_event_share_of_O", "evidence"]].round(2).to_string())
