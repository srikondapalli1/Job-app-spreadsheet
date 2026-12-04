# Methodology

This document describes every analytical choice in the Hackathon Intelligence Research System (v2). Numeric results live in
`data/results/*.csv` and in the interactive app (`app/index.html`); this file explains how they were produced and what they cannot show.

## 1. Questions the system can and cannot answer

| Can answer (with stated uncertainty) | Cannot answer |
|---|---|
| Which kinds of projects were submitted, and how crowded each kind is | Why judges chose a project (rubrics are mostly unpublished; scores are not public) |
| Whether projects with a given trait won more often than their own event's base rate, and whether that is repeatable across events | Whether a trait *causes* winning. Every result is an association |
| Which problem × approach combinations are rare in the corpus | Whether a rare combination is *valuable*. Rarity can mean "nobody needs it" or "too hard" |
| What external evidence exists for a problem, with dates | Market size or willingness to pay |

## 2. Data collection (src/collect_*.py, src/parse.py)

1. **Event discovery** – Devpost's public listing API, 14 agent queries and 19 finance queries, ended events from 2025-01-01, ≥15 registrants (1,882 raw candidates → 477 after metadata filters).
2. **Gallery probe** – page 1 of each candidate gallery. Galleries list winners first, which was verified on four fully-paged events, so page 1 shows whether results are marked.
3. **Selection** (`src/select_events.py`, reasons stored per event in `data/events_selected.json`)
   * *finance group*: the 25 events from v1, plus finance-purpose events found in v2 discovery (`FIN_ADD`).
     Events that merely tick Devpost's "Fintech" theme box (e.g. general university hackathons) are **excluded**, because their judges and incentives are not finance-specific.
   * *agent group*: agent-focused titles (agent / MCP / A2A / autonomous) with winners marked and ≥25 projects.
4. **Listings** – every project in every selected gallery (title, tagline, award strings from the gallery's JSON-LD, team avatars).
5. **Details** – the full project page for **all winner-badge projects** and for non-winners: all of them if the event has ≤260 (finance) / ≤100 (agent) non-winners, otherwise a **seeded random sample** of that size. Each row stores `sampling_prob`.
6. Raw HTML is cached (git-ignored) so every parser change can be re-run offline.

Nothing is guessed: a field that is absent on the page is stored as null/empty and counted in `data/coverage.json`.

## 3. Outcomes (src/outcomes.py)

Devpost shows a "Winner" ribbon for *any* prize, including credits and participation awards. v1 treated every ribbon as a win. In v2:

| tier | meaning | examples |
|---|---|---|
| 3 `placement` | ranked or overall/main prize | 1st/2nd/3rd, Grand Prize, Top Overall |
| 2 `named` | sponsor or category prize | "Best use of X", track winners |
| 1 `minor` | credits, licences, participation, honourable mention, surveys | "AI Grants India Credits" |
| 0 | no ribbon | |

* **Primary outcome = `prize` (tier ≥ 2).** Sensitivity outcomes: `placement` (tier 3) and `any_badge` (v1's definition).
* Sponsor prizes (`sponsor_prizes`) and overall placements remain separate fields; the placement-only analysis excludes sponsor prizes.
* The tier classifier is a short regex rule set (see file). All distinct award strings (about 470) were read and the rules adjusted until none was clearly misclassified; no independent second reader checked them.

### Outcome status per event
`results_marked` (≥1 prize winner marked) · `only_minor_marks` · `unknown_not_announced` (no marks and the API says winners were not announced) · `unknown_unmarked` · `no_projects`.
**Projects in events without marked results are `unknown`, never "non-winners".** They are used for the crowd/saturation maps only, never as losers.
Within `results_marked` events, a project without a ribbon is a *confirmed non-winner* only in the sense "no prize is marked for it on Devpost"; unmarked prizes cannot be excluded.

## 4. Event-adjusted lift (src/stats.py)

For a subset S (a cluster, trait or combination):

* **O** – observed winners in S, over events with marked results.
* **E = Σₑ nₛ,ₑ · Wₑ/Nₑ** – winners expected if S won at each event's own base rate (Wₑ winners of Nₑ listed projects). This controls for number of submissions, number of awards and event size, because every project is compared with its own event.
* **SIR = O/E** (a standardised incidence ratio, the "lift"). 1.0 = chance.

For analyses that need full text (traits), non-winners were sampled; their counts are re-weighted by 1/`sampling_prob` (Horvitz–Thompson) so that nₛ,ₑ estimates the whole event. Cluster and title/tagline tag analyses use the complete listing and need no weights.

### Uncertainty (four views, because ~100–400 winners support none of them alone)
1. **Exact Poisson (Garwood) CI** on O, scaled by E. Treats events as fixed; assumes O is Poisson (slightly conservative).
2. **Event-cluster bootstrap CI** – resamples whole events; this widens the interval when a result depends on a few events.
3. **Stratified permutation p-value** – winners are redrawn within each event (hypergeometric), the exact null for "the trait is unrelated to winning inside an event" (mid-p, two-sided).
4. **Random-effects meta-analysis (DerSimonian–Laird)** of per-event risk ratios: pooled RR, I² and the fraction of events pointing the same way – this is the "is it repeatable?" view.

### Description-length adjustment (full-text analyses)
Winners write longer pages than non-winners (about +0.3 SD of log length within an event), and every keyword tag fires more often in longer text. Without a correction, any keyword trait looks associated with winning.
For all analyses that use full-text traits, expected winners are therefore computed **inside event × description-length tercile strata** (stratum sizes estimated with the sampling weights, winner counts exact). Bootstrap and leave-one-event-out still resample and drop whole events.
Both versions are reported (`length_adjusted` column), and `src/selfcheck.py` shows the effect on random keyword-like traits: a trait whose hit rate rises with page length is labelled "supported" in about 46% of trials without the correction and about 1% with it. Cluster analyses use title and tagline only, so they need no correction.
The event fixed-effect regressions include a within-event z-score of log length in their adjusted models. Statsmodels warns that cluster-robust covariances are not fully supported with frequency weights; point estimates are unaffected, and standard errors (clustered on 82 or fewer events) should be read as approximate.

Plus: **leave-one-event-out (LOEO)** SIR range and the event whose removal moves it most; **empirical-Bayes shrinkage** across each tested family (`SIR_shrunk`); **Benjamini–Hochberg q-values** per family.

### Evidence labels (`evidence`)
* `supported` – exact CI and bootstrap CI both exclude 1, q < 0.10, LOEO stays on the same side of 1 in every leave-out, and no single event supplies ≥60 % of O.
* `directional` – one CI excludes 1 and LOEO is stable.
* `fragile` – a CI excludes 1 but the result flips on removing an event or one event dominates.
* `uncertain` – both CIs include 1.
* `insufficient (E<3)` – fewer than three expected winners: no inference attempted.

`src/selfcheck.py` draws random traits that are independent of winning within an event (and, separately, traits whose hit rate rises with page length) and reports how often each label fires on the real event structure. Random traits are called "supported" in 0-0.2% of trials and "directional" in about 5%, so a single "directional" label is weak evidence.

## 5. Winner vs non-winner within the same event (src/analysis_features.py)

* **Event fixed-effects logistic regression** (frequency-weighted, event-clustered robust SEs) of winning on each trait; continuous traits are z-scored *within event*. Three models: event effects only; event + description length; event + length + problem-cluster effects ("same event, same category").
  If an odds ratio shrinks toward 1 after conditioning on cluster, the trait mostly marks *what kind of problem* was chosen, not *how* it was built.
* **Technology vs problem specificity**: logistic models trained on other events are evaluated on each held-out event (leave-one-event-out), using only technology features, only problem-space/specificity features, only demo artefacts, or combinations. AUC is averaged over held-out events weighted by their winner count. This asks directly: do winners use different technology, or apply familiar technology to more specific problems?
* **Judging-criteria meta-regression** (exploratory): per-event log risk ratios regressed on the share of criteria weight devoted to innovation/technical/impact/presentation/sponsor-tech, for events that publish criteria.

## 6. Features (src/codebook.py, src/features.py)
All features are rule-based over title, tagline, full description and Devpost "built with" tags. They are **proxies**:

| requested characteristic | operational definition | known weakness |
|---|---|---|
| narrow workflow vs broad platform | `scope_narrow`: no platform/ecosystem/suite words in title/tagline, ≤3 problem domains and a named standard or persona; `scope_broad`: platform words or ≥5 domains | keyword-driven; "platform" is sometimes just a word |
| specific vs generic problem | `specific_problem`: ≥2 named standards/regulations/artefacts (e.g. SAR, ACH, covenant, 3-way match) or one plus a named persona | favours jargon-rich text |
| agentic vs non-agentic | `agentic_impl`: tool-calling/orchestration/MCP/framework evidence in text **and** an agent tag; `agent_washing`: "agent" in tagline with no implementation evidence | cannot read code |
| memory and learning | memory/learning/self-improvement vocabulary or memory-framework tags | "learns" is often marketing |
| human-in-the-loop | approval/escalation/HITL vocabulary | |
| real-world APIs | built-with tags matching a curated list of external services | cannot tell sandbox from production |
| sponsor technology | event's sponsor/prize/title tokens present in text or tags | sponsor lists partly missing |
| multimodal | vision/OCR/voice/video vocabulary or tags | |
| measurable outcomes | ≥2 numeric result claims (percentages, latencies, accuracy…) | self-reported |
| technical complexity | number of built-with tags, number of technical-approach tags, within-event top quartile | **not** engineering quality |
| demo quality | observable artefacts only: video, live (non-repo) link, repo, images | not demo quality as judged live |
| user-facing experience | UI framework tags or UI vocabulary | |

`likes` is stored and appears in `feature_lift.csv` but is **not interpreted**: likes accumulate after results are public, so they follow winning rather than predict it. In the category-controlled regression, category levels with no winner-vs-non-winner variation are dropped (they only cause perfect separation) and the design matrix is rank-deficient by construction (events nest inside populations); the trait coefficient is estimated by pseudo-inverse and its standard error is approximate.

Accuracy of the main proxies was checked against a small analyst-labelled sample (`docs/VALIDATION.md`). `human_in_loop` failed that check and is not interpreted; `specific_problem` and `scope_narrow` are strict rules with low recall and are named that way in the app.

## 7. Clustering and maps
* Embedding: `sentence-transformers/all-MiniLM-L6-v2` (384-d, via fastembed; chosen after `bge-small-en-v1.5` ran ~20× slower in this environment) on **title + tagline** for every project (identical information for winners and non-winners – full text would give winners systematically richer embeddings and bias cluster membership).
* k-means fitted **separately within the finance population (k = 24) and the agent population (k = 30)**, so the two kinds of event do not share cluster definitions. 80%-subsample stability (ARI) is about 0.45 for finance and 0.58 for agent: boundaries are soft. TF-IDF terms and exemplar titles are stored in `data/clusters_auto.json`; names in `data/cluster_names.json` were written by the analyst from those terms and exemplars. The first clustering (k = 36, joint) was replaced because PayPal-event projects dominated some clusters.
* UMAP (cosine, 30 neighbours) for the project map.

## 8. Combinations (src/analysis_combos.py)
* **Six pre-specified hypotheses** (confirmatory; listed in the file before any result was seen, each reported length-adjusted and unadjusted): finance-ops × memory, agent-infrastructure × financial workflows, payments × conditional execution, quant finance × simulation, compliance × autonomous agents, consumer finance × multimodal. For each: lift of A∧B, A-only and B-only, plus the event-FE interaction odds ratio.
* **Exploratory grid** of all domain × approach pairs with ≥20 projects, BH-corrected. Reported in full, including nulls, so interesting-looking cells can be read against the number of tests run.
* **Co-occurrence ratio** = corpus share(A∧B) / (share(A)·share(B)): below 1 means the pair is rarer than independence predicts.

## 9. Opportunity analysis (src/opportunities.py, data/evidence.json)
Four dimensions are kept separate and never merged into one score:
* **Market gap (0–3)** – only from registered, dated sources (`data/evidence.json`). Vendor material and unverifiable figures cap the score and are flagged.
* **Hackathon gap** – computed: projects touching the topic per 1,000 listed, relative to crowded benchmark topics; plus outcomes of those projects.
* **Feasibility (0–3)** – analyst judgement with a stated rationale and data/API dependencies.
* **Judging fit** – computed per event in the analyzer from sponsor and track overlap (criteria only if the event publishes them).
Each opportunity has a mandatory `why_gap_may_exist`. "Zero projects" is never treated as evidence of demand.

## 10. Replication of v1
`src/analysis_v1_replication.py` maps v1's cluster assignments to v2 projects by URL and re-estimates each v1 cluster under v1's own definition (any badge, 13 events) and under the v2 definitions with leave-one-event-out. v1's top cluster rested on a handful of judged projects whose awards were credits.

## 11. Limitations (read before using any number)
1. ~100–400 winners overall; most clusters have too few expected winners for firm conclusions. Labels say so.
2. Winner ribbons mix event-specific prize structures; sponsor-prize winners may have been selected by the sponsor, not the main judges.
3. Marked winners may be incomplete for some events; unmarked ≠ lost. Events without marks are excluded from outcome analyses.
4. Selection: events are those discoverable via Devpost search and selected by the rules above; finance events are partly curated. Events not on Devpost are absent.
5. Text features are proxies from what teams wrote; polished writing correlates with winning and with feature detection.
6. Title/tagline clustering misclassifies some projects; full-text analyses use sampled non-winners (re-weighted).
7. Temporal drift: 2025 and 2026 events differ in available tools; trend tests are exploratory.
8. External evidence is dated at the source page; several sources are vendor-sponsored or trade press, and some could not be fetched (flagged `UNVERIFIED`).
