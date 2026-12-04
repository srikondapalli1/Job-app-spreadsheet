"""Event-stratified inference engine.

Unit of analysis: a project inside an event whose results are marked. For a subset S (cluster, feature, combination):
  O = observed winners in S
  E = sum_e n_{S,e} * (W_e / N_e)      expected winners if S's projects won at their own event's base rate
  SIR = O / E                          event-adjusted relative win-rate lift (a standardised incidence ratio)
Uncertainty is reported four ways because no single method is adequate with ~100-400 winners:
  1. exact Poisson (Garwood) CI on O, scaled by E                     (assumes events are fixed)
  2. event-cluster bootstrap CI (resamples whole events)              (acknowledges between-event variability)
  3. stratified permutation p (hypergeometric within each event)       (exact null: winners are exchangeable within event)
  4. random-effects meta-analysis across events (DerSimonian-Laird)    (is the effect repeatable event to event?)
plus leave-one-event-out (LOEO), empirical-Bayes shrinkage across the tested family, and Benjamini-Hochberg FDR.
Sampled-detail universes use Horizontal-Thompson weights w = 1/sampling_prob so n_{S,e} estimates the FULL event count.
"""
import numpy as np, pandas as pd
from scipy import stats as st
from statsmodels.stats.multitest import multipletests

class Universe:
    """df must have: event, y (0/1 outcome), w (weight, 1 for complete data). ev: DataFrame indexed by slug with N (full listed) and W (winners)."""
    def __init__(self, df, ev, outcome_col, parent=None):
        self.events = list(ev.index)
        # parent: optional mapping stratum -> real event (used when expected counts are computed within sub-strata such as event x length bin;
        # bootstrap and leave-one-event-out then still resample / drop WHOLE events)
        par = [parent[e] if parent is not None else e for e in self.events]
        self.pevents = list(dict.fromkeys(par)); pi = {e: i for i, e in enumerate(self.pevents)}
        self.pidx = np.array([pi[e] for e in par]); self.mp = len(self.pevents)
        self.eidx = {e: i for i, e in enumerate(self.events)}
        self.N = ev["N"].to_numpy(float); self.W = ev["W"].to_numpy(float)
        self.rate = self.W / self.N
        d = df[df.event.isin(self.eidx)].copy()
        self.df = d.reset_index(drop=True)
        self.ei = self.df.event.map(self.eidx).to_numpy()
        self.y = self.df[outcome_col].to_numpy(float)
        self.w = self.df["w"].to_numpy(float) if "w" in self.df else np.ones(len(self.df))
        self.m = len(self.events)
    def per_event(self, mask):
        m = np.asarray(mask, bool)
        O = np.bincount(self.ei[m], weights=self.y[m], minlength=self.m)
        n = np.bincount(self.ei[m], weights=self.w[m], minlength=self.m)
        n = np.minimum(n, self.N)
        return O, n, n * self.rate

def garwood(O, alpha=0.05):
    lo = 0.0 if O == 0 else st.chi2.ppf(alpha / 2, 2 * O) / 2
    hi = st.chi2.ppf(1 - alpha / 2, 2 * (O + 1)) / 2
    return lo, hi

def perm_p(U, n, O_obs, rng, K=3000):
    """two-sided mid-p from stratified hypergeometric null."""
    ok = (n >= 0.5) & (U.W > 0) & (U.W < U.N)
    if not ok.any(): return np.nan
    sim = np.zeros(K)
    for i in np.where(ok)[0]:
        sim += rng.hypergeometric(int(U.W[i]), int(U.N[i] - U.W[i]), int(min(round(n[i]), U.N[i])), size=K)
    ge = (sim >= O_obs).mean() - 0.5 * (sim == O_obs).mean(); le = (sim <= O_obs).mean() - 0.5 * (sim == O_obs).mean()
    return float(min(1.0, 2 * min(ge, le)))

def boot_ci(U, Oe, Ee, rng, B=2000):
    Op = np.bincount(U.pidx, weights=Oe, minlength=U.mp); Ep = np.bincount(U.pidx, weights=Ee, minlength=U.mp)
    cnt = rng.multinomial(U.mp, np.ones(U.mp) / U.mp, size=B)
    o = cnt @ Op; e = cnt @ Ep
    ok = e > 0
    if ok.sum() < B * 0.8: return (np.nan, np.nan)
    s = o[ok] / e[ok]
    return tuple(np.percentile(s, [2.5, 97.5]))

def dl_meta(U, mask, min_n=2):
    """random-effects pooled RR across events (0.5 continuity). returns rr, lo, hi, I2, tau2, k, frac_pos"""
    m = np.asarray(mask, bool)
    a = np.bincount(U.ei[m], weights=U.y[m], minlength=U.m)
    n1 = np.minimum(np.bincount(U.ei[m], weights=U.w[m], minlength=U.m), U.N)
    tot_w = U.W; c = tot_w - a; n0 = U.N - n1
    use = (n1 >= min_n) & (n0 >= min_n) & (tot_w >= 1)
    if use.sum() < 3: return (np.nan,) * 5 + (int(use.sum()), np.nan)
    a_, n1_, c_, n0_ = a[use], n1[use], c[use], n0[use]
    lrr = np.log(((a_ + .5) / (n1_ + .5)) / ((c_ + .5) / (n0_ + .5)))
    v = 1 / (a_ + .5) - 1 / (n1_ + .5) + 1 / (c_ + .5) - 1 / (n0_ + .5)
    wf = 1 / v; mu_f = (wf * lrr).sum() / wf.sum(); Q = (wf * (lrr - mu_f) ** 2).sum(); k = len(lrr)
    tau2 = max(0.0, (Q - (k - 1)) / (wf.sum() - (wf ** 2).sum() / wf.sum()))
    wr = 1 / (v + tau2); mu = (wr * lrr).sum() / wr.sum(); se = np.sqrt(1 / wr.sum())
    I2 = max(0.0, (Q - (k - 1)) / Q) if Q > 0 else 0.0
    return (float(np.exp(mu)), float(np.exp(mu - 1.96 * se)), float(np.exp(mu + 1.96 * se)), float(I2), float(tau2), k, float((lrr > 0).mean()))

def analyse(U, masks, seed=0, K=3000, B=2000, min_O_for_meta=0):
    """masks: dict name -> boolean array over U.df rows. returns DataFrame."""
    rng = np.random.default_rng(seed); rows = []
    for name, mask in masks.items():
        mask = np.asarray(mask, bool)
        Oe, n, Ee = U.per_event(mask)
        O, E = Oe.sum(), Ee.sum(); nS = n.sum()
        r = dict(group=name, n_rows=int(mask.sum()), n_eligible=float(nS), n_events=int((n > 0).sum()), n_events_with_win=int((Oe > 0).sum()),
                 O=float(O), E=float(E), obs_rate=O / nS if nS else np.nan, exp_rate=E / nS if nS else np.nan)
        if E <= 0 or mask.sum() == 0:
            rows.append(r); continue
        r["SIR"] = O / E; lo, hi = garwood(int(round(O))); r["ci_lo"], r["ci_hi"] = lo / E, hi / E
        r["boot_lo"], r["boot_hi"] = boot_ci(U, Oe, Ee, rng, B)
        r["p_perm"] = perm_p(U, n, O, rng, K)
        # leave-one-event-out (whole events, even when expectations are computed within sub-strata)
        Op = np.bincount(U.pidx, weights=Oe, minlength=U.mp); Ep = np.bincount(U.pidx, weights=Ee, minlength=U.mp)
        with np.errstate(divide="ignore", invalid="ignore"):
            l = (O - Op) / (E - Ep)
        contributing = (Ep > 0) | (Op > 0)
        if contributing.sum() >= 2:
            lv = np.where(contributing, l, np.nan)
            r["loeo_min"], r["loeo_max"] = np.nanmin(lv), np.nanmax(lv)
            with np.errstate(divide="ignore", invalid="ignore"):
                dev = np.abs(np.log(np.where(lv > 0, lv, np.nan) / r["SIR"])) if O > 0 else np.abs(lv - r["SIR"])
            infl = np.nanargmax(dev) if np.isfinite(dev).any() else None
            r["loeo_worst_event"] = U.pevents[int(infl)] if infl is not None else None
            fin = contributing & np.isfinite(lv)
            r["loeo_same_side"] = bool(np.all(lv[fin] > 1) if r["SIR"] > 1 else np.all(lv[fin] < 1))
            r["top_event_share_of_O"] = float(Op.max() / O) if O > 0 else 0.0
        rr, mlo, mhi, I2, tau2, k, fp = dl_meta(U, mask)
        r.update(meta_rr=rr, meta_lo=mlo, meta_hi=mhi, I2=I2, tau2=tau2, meta_k=k, frac_events_pos=fp)
        rows.append(r)
    T = pd.DataFrame(rows)
    return T

def finalize(T, alpha_q=0.10):
    """adds shrinkage, FDR and an evidence label. Call once per family of tests."""
    T = T.copy()
    ok = T["SIR"].notna() & (T["E"] > 0)
    if ok.sum() >= 5:
        s, e = T.loc[ok, "SIR"].to_numpy(), T.loc[ok, "E"].to_numpy()
        # moment estimate of between-group variance of true lifts around mean 1 (gamma prior mean 1, var tau2)
        excess = np.average((s - 1) ** 2 - 1 / e, weights=e)
        tau2 = max(excess, 0.02); a = 1 / tau2
        T.loc[ok, "SIR_shrunk"] = (T.loc[ok, "O"] + a) / (T.loc[ok, "E"] + a)
        T.attrs["prior_strength_a"] = float(a)
    p = T["p_perm"].fillna(1.0).to_numpy()
    T["q_fdr"] = multipletests(p, method="fdr_bh")[1] if len(p) else p
    def lab(r):
        if not np.isfinite(r.get("SIR", np.nan)): return "no_data"
        if r["E"] < 3: return "insufficient (E<3)"
        sig_exact = r["ci_lo"] > 1 or r["ci_hi"] < 1
        sig_boot = (r["boot_lo"] > 1 or r["boot_hi"] < 1) if np.isfinite(r["boot_lo"]) else False
        stable = bool(r.get("loeo_same_side", False)) and r.get("top_event_share_of_O", 1) < 0.6
        if sig_exact and sig_boot and r["q_fdr"] < alpha_q and stable: return "supported"
        if (sig_exact or sig_boot) and stable: return "directional"
        if sig_exact or sig_boot: return "fragile (driven by few events)"
        return "uncertain"
    T["evidence"] = T.apply(lab, axis=1)
    return T

# ---------- self-check: do the labels behave under a true null? ----------
def null_calibration(U, masks, n_rep=200, seed=1, K=400, B=300):
    """Shuffle winners within events (keeps every event's base rate exactly) and count how often labels fire."""
    rng = np.random.default_rng(seed); fire = {"supported": 0, "directional": 0, "any_ci_excl_1": 0}; tot = 0; y0 = U.y.copy()
    byev = [np.where(U.ei == i)[0] for i in range(U.m)]
    sel = list(masks.items())[:40]
    for _ in range(n_rep // 20):
        for idx in byev: U.y[idx] = rng.permutation(y0[idx])
        T = finalize(analyse(U, dict(sel), seed=int(rng.integers(1e9)), K=K, B=B))
        tot += len(T); fire["supported"] += (T.evidence == "supported").sum(); fire["directional"] += (T.evidence == "directional").sum()
        fire["any_ci_excl_1"] += ((T.ci_lo > 1) | (T.ci_hi < 1)).sum()
    U.y[:] = y0
    return {k: v / tot for k, v in fire.items()} | {"n_tests": tot}

def event_effects(U, mask, min_n=2):
    """per-event log risk ratio (S vs not-S) with variance; used for meta-analysis, meta-regression and event comparison plots."""
    m = np.asarray(mask, bool)
    a = np.bincount(U.ei[m], weights=U.y[m], minlength=U.m)
    n1 = np.minimum(np.bincount(U.ei[m], weights=U.w[m], minlength=U.m), U.N)
    c = U.W - a; n0 = U.N - n1
    use = (n1 >= min_n) & (n0 >= min_n) & (U.W >= 1)
    lrr = np.full(U.m, np.nan); v = np.full(U.m, np.nan)
    lrr[use] = np.log(((a[use] + .5) / (n1[use] + .5)) / ((c[use] + .5) / (n0[use] + .5)))
    v[use] = 1 / (a[use] + .5) - 1 / (n1[use] + .5) + 1 / (c[use] + .5) - 1 / (n0[use] + .5)
    return lrr, v, use, a, n1

def meta_regression(lrr, v, X, names):
    """WLS of per-event log RR on event-level moderators (exploratory). returns DataFrame coef, se, p"""
    import statsmodels.api as sm
    ok = np.isfinite(lrr) & np.all(np.isfinite(X), axis=1)
    if ok.sum() < 8: return None
    Xd = sm.add_constant(X[ok]); res = sm.WLS(lrr[ok], Xd, weights=1 / (v[ok] + 0.05)).fit()
    return pd.DataFrame({"term": ["const"] + names, "coef": res.params, "se": res.bse, "p": res.pvalues}).assign(k_events=int(ok.sum()))

def fe_logit(d, ycol, xcols, wcol="w", extra_fe=None, cluster="event"):
    """logistic regression with event fixed effects (and optional category fixed effects), freq-weighted, event-clustered robust SEs.
    xcols should be 0/1 or within-event z-scored. Events with no outcome variation are dropped (they carry no information)."""
    import statsmodels.api as sm
    g = d.groupby("event")[ycol].agg(["sum", "count"]); keep = g[(g["sum"] > 0) & (g["sum"] < g["count"])].index
    x = d[d.event.isin(keep)].copy()
    if extra_fe:   # drop category levels with no within-level outcome variation (they only cause separation), then re-check events
        for _ in range(2):
            g2 = x.groupby(extra_fe)[ycol].agg(["sum", "count"]); x = x[x[extra_fe].isin(g2[(g2["sum"] > 0) & (g2["sum"] < g2["count"])].index)]
            g = x.groupby("event")[ycol].agg(["sum", "count"]); keep = g[(g["sum"] > 0) & (g["sum"] < g["count"])].index; x = x[x.event.isin(keep)]
    parts = [x[xcols].astype(float), pd.get_dummies(x["event"], drop_first=True, dtype=float)]
    if extra_fe: parts.append(pd.get_dummies(x[extra_fe].astype(str), prefix="fe", drop_first=True, dtype=float))
    X = pd.concat(parts, axis=1); X.insert(0, "const", 1.0)
    try:
        res = sm.GLM(x[ycol].astype(float), X, family=sm.families.Binomial(), freq_weights=x[wcol]).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(x[cluster])[0]}, maxiter=100)
    except Exception as e:
        return None
    out = pd.DataFrame({"term": xcols, "OR": np.exp(res.params[xcols]), "lo": np.exp(res.conf_int().loc[xcols, 0]), "hi": np.exp(res.conf_int().loc[xcols, 1]), "p": res.pvalues[xcols]})
    out["n_events"] = len(keep); out["n_rows"] = len(x); out["n_winners"] = float(x[ycol].sum())
    return out
