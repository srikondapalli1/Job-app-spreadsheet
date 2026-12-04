"""Stage 9: negative-space / opportunity analysis. Four separate dimensions - never blended into one hidden score:
  market_gap       : strength of dated, sourced evidence of a real problem (rubric 0-3, from data/evidence.json only)
  hackathon_gap    : COMPUTED from the corpus - how many projects touch the topic (listing-level, complete) and what happened to them
  feasibility      : can a convincing working prototype be built in ~6-24h with public data/APIs? (rubric 0-3, rationale stated)
  judging_fit      : computed per event in analyzer.py (sponsor/criteria overlap); here only the generic track mapping.
An empty topic is NOT an opportunity by itself: each entry carries `why_gap_may_exist`."""
import sys, os, json, re, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common_analysis import *
I = re.I
def R(s): return re.compile(s, I)
PM = r"prediction[- ]market|polymarket|kalshi|manifold|forecasting market"
OPP = [
 dict(id="pm_insider", title="Prediction-market insider-trading / suspicious-bet detection", tracks=["Markets & Trading", "Compliance & Financial Crime"],
      probe_all=[R(PM), R(r"insider|suspicious|surveil|manipulat|wash[- ]trad|front[- ]?run|integrity|whale|anomal")],
      evidence=["pm_insider_1", "pm_insider_2", "pm_insider_3", "pm_insider_4", "pm_insider_5"],
      market_score=3, market_note="Multiple dated 2026 reports of federal, CFTC-adjacent and congressional scrutiny; platform self-reports of investigations.",
      feasibility_score=2, feasibility_note="Public trade and market data exist (e.g. Polymarket on-chain/CLOB data); known controversial cases give an out-of-sample test set. Ground-truth labels of actual insider trading are scarce, so the demo must be framed as anomaly ranking with explainable features, not accusation.",
      why_gap_may_exist="No labelled ground truth; accusing wallets is legally sensitive; resolution-time information needs news timestamps; few teams are comfortable with on-chain data. Prediction-market hackathon projects skew toward trading bots (arbitrage/research), not surveillance.",
      sponsor_keywords=["you.com", "nimble", "cognee", "mongodb", "google", "deepmind"]),
 dict(id="pm_resolution", title="Evidence-based prediction-market resolution & dispute adjudication", tracks=["Markets & Trading", "Compliance & Financial Crime"],
      probe_all=[R(PM), R(r"resolution|resolve|oracle|dispute|\buma\b|arbitrat|adjudicat|ambigu")],
      evidence=["pm_res_1", "pm_res_2"],
      market_score=2, market_note="Trade-press reports of controversial disputed resolutions; dates/figures partly unverified (see evidence caveats).",
      feasibility_score=2, feasibility_note="Resolution rules are public text; agent retrieves cited evidence (search sponsors) and drafts a resolution with confidence + dissent. Quality is judged by agreement with past rulings, which are public.",
      why_gap_may_exist="Value depends on trusting an agent with outcome decisions; hard to evaluate beyond a few cases; platforms control the real process.",
      sponsor_keywords=["you.com", "nimble", "cognee"]),
 dict(id="agent_identity", title="Bank-side recognition and authorization of customers' AI agents (know-your-agent, scoped delegation, liability trail)", tracks=["Agentic Payments", "Compliance & Financial Crime"],
      probe_all=[R(r"know your agent|\bkya\b|agent (?:identity|passport|credential|wallet)|verifiable credential|delegat|mandate|scoped (?:permission|access)|authori[sz]|on behalf of"), R(r"agent")],
      evidence=["agent_id_1", "agent_id_2", "agent_id_3", "agent_id_4"],
      market_score=2, market_note="Consistent Nov 2026 reporting that banks block or cannot identify customer agents and are shifting liability to customers; mostly trade press, opinion and analyst blogs.",
      feasibility_score=3, feasibility_note="Fully demoable with a simulated bank + agent client; no regulated data required.",
      why_gap_may_exist="NOT empty: agent mandates/limits/identity are a heavily populated hackathon theme (see computed counts). The open slice is the bank-side verification and liability-evidence view, not another spending limit.",
      sponsor_keywords=["coder", "google", "monk"]),
 dict(id="ai_advice_record", title="Regulator-ready record of what an AI told a client (investment-services supervision)", tracks=["Compliance & Financial Crime"],
      probe_all=[R(r"audit trail|record[- ]?keeping|supervis|provenance|explainab|log(?:ging)?\b|compliance record|mifid"), R(r"advis|investor|client|retail|chatbot|assistant|recommendation")],
      evidence=["reg_rec_1", "reg_rec_2", "reg_rec_3"],
      market_score=2, market_note="ESMA announced (2026-12-01) a coordinated supervisory action on firms' use of AI in investment services; FCA published good/poor-practice examples (2026-11-26). No specific record-keeping rule for AI agents was found.",
      feasibility_score=3, feasibility_note="Mostly retrieval + structured logging + rule checks against a policy; strong live demo possible.",
      why_gap_may_exist="Unglamorous; the value is in compliance workflow rather than a flashy agent.",
      sponsor_keywords=["cognee", "mongodb", "archil", "coder"]),
 dict(id="vendor_bank_change", title="Vendor bank-detail change verification in AP", tracks=["Finance Ops", "Compliance & Financial Crime"],
      probe_all=[R(r"vendor|supplier|payee|beneficiary|invoice"), R(r"bank (?:detail|account) change|account change|bank change|callback|call[- ]back|\bbec\b|invoice fraud|payee (?:verif|valid)|account (?:valid|verif)|lookalike")],
      evidence=["vendor_fraud_1", "vendor_fraud_2", "vendor_fraud_3"],
      market_score=2, market_note="Business-email-compromise is reported as a leading fraud vector in 2026 surveys; the vendor-validation statistics come from a vendor-sponsored survey and are unverified.",
      feasibility_score=3, feasibility_note="Self-contained with synthetic email/invoice data; needs account-validation APIs for realism.",
      why_gap_may_exist="Generic 'invoice fraud' is common in hackathons; the narrow vendor-change workflow with history-aware checks is thinner but may still overlap v1 'AP fraud' projects.",
      sponsor_keywords=["monk", "cognee", "mongodb"]),
 dict(id="aml_triage", title="AML alert triage that learns from past closures", tracks=["Compliance & Financial Crime"],
      probe_all=[R(r"\baml\b|anti[- ]money|transaction monitoring|\bsar\b|suspicious activity|sanction"), R(r"triage|false positive|alert|investigat|narrative|prioriti|close|dispos")],
      evidence=["aml_1", "aml_2", "aml_3"],
      market_score=2, market_note="Vendor and research-firm material consistently reports very high AML false-positive rates; no authoritative primary study was found.",
      feasibility_score=2, feasibility_note="Public synthetic AML datasets exist; realistic labels/closures are not public.",
      why_gap_may_exist="Likely already crowded in hackathons (AML is a stock track topic); the differentiator would be learning from analyst dispositions, which is hard to demo with synthetic data.",
      sponsor_keywords=["cognee", "mongodb", "google"]),
 dict(id="broker_delegation", title="Scoped delegation and takeover defence for agents trading through retail broker accounts", tracks=["Markets & Trading", "Compliance & Financial Crime"],
      probe_all=[R(r"broker|brokerage|alpaca|robinhood|interactive brokers|trading account|\bibkr\b"), R(r"permission|scope|api key|delegat|takeover|take over|limit|guardrail|kill ?switch|approval")],
      evidence=["broker_1", "broker_2", "broker_3"],
      market_score=1, market_note="IOSCO (2026-11-16) documents rising AI-assisted account takeover at intermediaries, and trade press reports brokers connecting AI agents to accounts; evidence for agent-specific API-key abuse is NOT established.",
      feasibility_score=3, feasibility_note="Alpaca-style paper trading APIs make this demoable end to end.",
      why_gap_may_exist="Guardrails on trading agents are a common hackathon pattern (risk dashboards, kill switches); the takeover-specific angle lacks direct evidence.",
      sponsor_keywords=["coder", "google"]),
 dict(id="deepfake_approval", title="Out-of-band verification for AI-voice/video 'executive' payment approvals", tracks=["Compliance & Financial Crime", "Finance Ops"],
      probe_all=[R(r"deepfake|voice clon|cloned voice|impersonat|ceo fraud|executive fraud|synthetic voice"), R(r"approv|wire|payment|cfo|executive|ceo|treasury|transfer")],
      evidence=["deepfake_1", "deepfake_2"],
      market_score=2, market_note="Trade press and vendor statistics report rising deepfake payment fraud; adoption data for call-back controls was not found.",
      feasibility_score=2, feasibility_note="Live voice-clone demos are risky (latency, ethics); a verification workflow with simulated attackers is easier.",
      why_gap_may_exist="Voice projects underperform in this corpus and live-audio demos fail often.",
      sponsor_keywords=["google", "deepmind"]),
 dict(id="agent_herding", title="Correlated-behaviour (herding) testing for populations of trading agents", tracks=["Markets & Trading"],
      probe_all=[R(r"herd|correlated|systemic|flash crash|monoculture|circuit breaker|market[- ]wide|contagion"), R(r"agent|trading|bot|llm")],
      evidence=["herding_1", "herding_2", "herding_3"],
      market_score=2, market_note="Bank of England speeches (June and November 2026) discuss AI-agent herding, simulation work with the BIS Innovation Hub/Bundesbank and kill-switch-style guardrails.",
      feasibility_score=2, feasibility_note="Agent-based market simulation is feasible; the credibility of results depends on realistic market microstructure.",
      why_gap_may_exist="Requires a market simulator and several heterogeneous agents; results are hard to validate within hours.",
      sponsor_keywords=["google", "deepmind", "coder"]),
 dict(id="ap_exceptions", title="Learning agent for AP invoice exceptions", tracks=["Finance Ops"],
      probe_all=[R(r"invoice|accounts? payable|\bap\b|three[- ]way|purchase order|\bpo\b|vendor"), R(r"exception|discrepanc|mismatch|non[- ]po|short[- ]?pay|price variance|dispute|learn")],
      evidence=["ap_1"],
      market_score=1, market_note="Only evidence found: 77% of organisations still manually enter invoices (IFOL 2026 via a vendor blog). No verified exception-rate statistic was found, so earlier '68% of AP time' style figures are NOT used.",
      feasibility_score=3, feasibility_note="Synthetic invoices/POs plus a memory layer demonstrably improve over time.",
      why_gap_may_exist="Winners already exist here (e.g. Syndicate by Maximor); the topic is a sponsor-world match rather than an unexplored gap.",
      sponsor_keywords=["monk", "cognee", "mongodb"]),
]
COMPARE = {"agent shopping/checkout": R(r"shopping|checkout|buy(?:ing)?|purchas"), "spend limits/mandates": R(r"spend(?:ing)? (?:limit|polic|cap)|mandate|guardrail"), "disputes/chargebacks": R(r"disput|chargeback"), "fraud/scam guard": R(r"fraud|scam")}
ev, feat = load(); D = pd.read_pickle(f"{DATA}/feat_detail.pkl")
P = pd.read_csv(f"{DATA}/projects.csv", usecols=["pid", "tagline"]); feat = feat.merge(P, on="pid")
short = (feat.title.fillna("") + ". " + feat.tagline.fillna("")).tolist()
full = {}
import gzip
for l in gzip.open(f"{DATA}/projects.jsonl.gz", "rt", encoding="utf-8"):
    p = json.loads(l)
    if p["detail_fetched"]: full[p["pid"]] = (p["title"] + ". " + (p["tagline"] or "") + "\n" + (p["description"] or ""))[:15000]
ev_ok = ev[ev.outcome_status == "results_marked"].index
E_ = json.load(open(f"{DATA}/evidence.json")); EV = {e["id"]: e for e in E_}
rows = []
def probe(rxs, texts): return np.array([all(r.search(t) for r in rxs) for t in texts])
for o in OPP + [dict(id="cmp_" + k, title="(comparison) " + k, probe_all=[v], evidence=[], market_score=None, tracks=[]) for k, v in COMPARE.items()]:
    m_short = probe(o["probe_all"], short)
    sel = feat.assign(m=m_short)
    n_all = int(m_short.sum()); n_fin = int((m_short & (feat.group == "finance")).values.sum()); n_ag = int((m_short & (feat.group == "agent")).values.sum())
    # full-text hits among detailed projects (HT weighted)
    Dm = D.assign(m=[all(r.search(full.get(k, "")) for r in o["probe_all"]) for k in D.pid])
    wD = np.where(Dm.any_badge == 1, 1.0, 1.0 / Dm.sampling_prob.fillna(1.0)); share_full = float((wD * Dm.m).sum() / wD.sum())
    # outcomes among title/tagline matches
    U = universe(ev, sel.assign(m=m_short), "prize", None)
    T = S.finalize(S.analyse(U, {"m": (U.df.m).to_numpy(bool)}, seed=2, K=3000, B=1500)).iloc[0].to_dict() if U.df.m.sum() > 0 else {}
    unk = sel[sel.m & ~sel.event.isin(ev_ok)]
    ex = sel[sel.m].sort_values("tier", ascending=False).head(6)
    rows.append(dict(id=o["id"], title=o["title"], tracks=o.get("tracks"), n_listing_matches=n_all, n_finance=n_fin, n_agent=n_ag, per_1000_listed=1000 * n_all / len(feat),
        share_full_text_est=share_full, n_matches_in_marked_events=int(U.df.m.sum()), prize_winners=T.get("O"), expected=T.get("E"), SIR=T.get("SIR"), ci_lo=T.get("ci_lo"), ci_hi=T.get("ci_hi"), evidence_label=T.get("evidence"),
        n_matches_unknown_outcome_events=int(len(unk)), market_score=o.get("market_score"), market_note=o.get("market_note"), feasibility_score=o.get("feasibility_score"), feasibility_note=o.get("feasibility_note"),
        why_gap_may_exist=o.get("why_gap_may_exist"), sponsor_keywords=o.get("sponsor_keywords"),
        evidence=[dict(id=i, **{k: EV[i][k] for k in ("publisher", "source_type", "date", "date_precision", "url", "supports", "caveat")}) for i in o["evidence"]],
        example_projects=[dict(title=r.title[:70], url=r.url, event=r.event, outcome=r.outcome_label) for r in ex.itertuples()]))
R = pd.DataFrame(rows)
# hackathon-gap tier relative to crowded comparators
crowd = R[R.id.str.startswith("cmp_")].per_1000_listed.median()
R["hackathon_gap"] = pd.cut(R.per_1000_listed / crowd, [-1, .05, .25, .6, 1e9], labels=["none (0-5% of crowded benchmark)", "sparse", "moderate", "crowded"])
R.to_json(f"{RES}/opportunities.json", orient="records", indent=1)
pd.set_option("display.width", 250)
print(R[["id", "n_listing_matches", "n_finance", "n_agent", "per_1000_listed", "share_full_text_est", "n_matches_in_marked_events", "prize_winners", "expected", "SIR", "hackathon_gap", "market_score", "feasibility_score"]].round(3).to_string())
