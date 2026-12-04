"""Stage 7: combinations. (a) six pre-specified hypotheses (confirmatory), (b) exploratory domain x approach grid with FDR."""
import sys, os, json, numpy as np, pandas as pd, warnings
sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from common_analysis import *
ev, _ = load(); D = pd.read_pickle(f"{DATA}/feat_detail.pkl")
D["dom_payments_conditional"] = 0
PRE = {  # name: (A column, B column, description)
 "H1 finance ops + persistent memory": ("dom_finance_ops", "persistent_memory"),
 "H2 agent infrastructure + financial workflows": ("dom_agent_infra", "dom_financial_workflows"),
 "H3 payments + conditional execution": ("dom_payments_checkout", "tech_conditional_execution"),
 "H4 quantitative finance + simulation": ("dom_quant_finance", "tech_simulation_backtest"),
 "H5 compliance + autonomous agents": ("dom_compliance", "agentic_impl"),
 "H6 consumer finance + multimodal": ("dom_personal_finance", "multimodal"),
}
DOMS = [c for c in D.columns if c.startswith("dom_") and D[c].dtype != float]
APPR = [c for c in D.columns if c.startswith("tech_") and c not in ("tech_rarity", "tech_n_rare")] + ["persistent_memory", "human_in_loop", "agentic_impl", "real_api", "multimodal", "uses_sponsor_tech", "specific_problem", "scope_narrow", "has_numeric_claims", "user_facing_ui"]
APPR = list(dict.fromkeys(APPR)); DOMS = [c for c in DOMS if 0.02 < D[c].mean() < 0.9]; APPR = [c for c in APPR if 0.02 < D[c].mean() < 0.9]
# crowd density: HT-estimated share of ALL sampled corpus (incl. events with unknown outcomes)
wall = np.where(D.any_badge == 1, 1.0, 1.0 / D.sampling_prob.fillna(1.0)); Wsum = wall.sum()
def corpus_share(m): return float((wall * m).sum() / Wsum)
pre_rows, grid_rows = [], []
import itertools
for la, grp in itertools.product((True, False), [None, "finance", "agent"]):
    U = universe(ev, D, "prize", grp, weighted=True, length_adjust=la); d = U.df
    gname = grp or "all"
    masks = {}
    for name, (a, b) in PRE.items():
        A, B = (d[a] == 1).to_numpy(), (d[b] == 1).to_numpy()
        masks[name + "|A&B"] = A & B; masks[name + "|A only"] = A & ~B; masks[name + "|B only"] = ~A & B
    T = S.finalize(S.analyse(U, masks, seed=5, K=3000, B=2000)); T["population"] = gname; T["length_adjusted"] = la
    inter = {}
    for name, (a, b) in PRE.items():
        dd = d.copy()
        if la: dd["event"] = dd.parent_event
        lw = np.log1p(dd.desc_words.fillna(0)); dd["zlen"] = (lw - lw.groupby(dd.event).transform("mean")) / (lw.groupby(dd.event).transform("std") + 1e-9)
        dd["AB"] = ((dd[a] == 1) & (dd[b] == 1)).astype(float); dd["Ax"] = (dd[a] == 1).astype(float); dd["Bx"] = (dd[b] == 1).astype(float)
        r = fe_ = S.fe_logit(dd, "prize", ["Ax", "Bx", "AB"] + (["zlen"] if la else []))
        if r is not None: inter[name] = r.set_index("term").loc["AB", ["OR", "lo", "hi", "p"]].to_dict()
    T["name"] = T.group.str.split("|").str[0]; T["part"] = T.group.str.split("|").str[1]
    T["interaction_OR"] = T.name.map(lambda n: inter.get(n, {}).get("OR")); T["interaction_lo"] = T.name.map(lambda n: inter.get(n, {}).get("lo")); T["interaction_hi"] = T.name.map(lambda n: inter.get(n, {}).get("hi")); T["interaction_p"] = T.name.map(lambda n: inter.get(n, {}).get("p"))
    pre_rows.append(T)
    # exploratory grid
    gm = {}; meta = {}
    for a in DOMS:
        A = (d[a] == 1).to_numpy()
        for b in APPR:
            if a == b: continue
            m = A & (d[b] == 1).to_numpy()
            if m.sum() >= 20: gm[f"{a}|{b}"] = m
    G = S.finalize(S.analyse(U, gm, seed=9, K=1500, B=800)); G["population"] = gname; G["length_adjusted"] = la
    G["dom"] = G.group.str.split("|").str[0]; G["appr"] = G.group.str.split("|").str[1]
    allD, allD_w = D.set_index("pid"), None
    G["corpus_share"] = [corpus_share(((D[a] == 1) & (D[b] == 1)).to_numpy()) for a, b in zip(G.dom, G.appr)]
    G["share_A"] = [corpus_share((D[a] == 1).to_numpy()) for a in G.dom]; G["share_B"] = [corpus_share((D[b] == 1).to_numpy()) for b in G.appr]
    G["cooccur_ratio"] = G.corpus_share / (G.share_A * G.share_B)   # <1 : combination rarer than independence predicts; >1: crowded
    grid_rows.append(G)
P = pd.concat(pre_rows); P.to_csv(f"{RES}/combos_prespecified.csv", index=False)
G = pd.concat(grid_rows); G.to_csv(f"{RES}/combos_grid.csv", index=False)
cols = ["population", "name", "part", "n_rows", "O", "E", "SIR", "ci_lo", "ci_hi", "p_perm", "loeo_min", "loeo_max", "interaction_OR", "interaction_p", "evidence"]
P1 = P[P.length_adjusted]; print(P1[P1.part == "A&B"][cols].round(2).to_string())
for la in (True, False):
    g = G[G.length_adjusted == la]; print("length_adjusted", la, "grid tested:", g.groupby("population").size().to_dict(), " supported:", (g.evidence == "supported").sum(), " directional:", (g.evidence == "directional").sum())
