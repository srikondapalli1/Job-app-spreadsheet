# Validation of the rule-based proxies

**What was done.** `src/validation_sample.py` draws a seeded sample of 40 full-text projects (20 prize winners, 20 non-winners, each with more than 80 words of description).
`src/validation_score.py` compares eight proxies with labels the analyst (the AI assistant that built the system) assigned by reading each project's tagline, built-with tags and first ~1,100 characters of description.
Results: `data/results/validation.csv`; the sample with text is `data/validation_sample.json`.

**What this is not.** It is not an independent human annotation. There is one labeller, the text was truncated, and n = 40 gives wide intervals (accuracy intervals in the CSV). Treat it as a smoke test that finds gross failures.
The labels were fixed before the scores were computed and were not changed afterwards. The proxies were not tuned on this sample.

| Proxy | Result on the sample | Verdict |
|---|---|---|
| `agentic_impl` | precision 1.00, recall 0.85, kappa 0.79 | usable |
| `persistent_memory` | precision 0.69, recall 1.00, kappa 0.75 | usable; over-fires on database "memory" (e.g. a memory-safety tool) |
| `multimodal` | precision 0.59, recall 0.91, kappa 0.57 | usable with care; over-fires on "voice" and "image" in non-multimodal contexts |
| `has_numeric_claims` | precision 0.50, recall 0.71, kappa 0.48 | weak; counts background statistics as claims |
| `real_api` | precision 0.93, recall 0.79, kappa 0.39 | high precision; high base rate (83% of the sample) makes kappa low |
| `human_in_loop` | 0 of 6 labelled positives found, 3 false positives | **unreliable. Findings about human-in-the-loop are not interpreted** |
| `specific_problem` | precision 1.00, recall 0.08 | a strict "jargon-dense" rule, not a measure of narrow problems; reads as `jargon-dense specific problem` |
| `scope_narrow` | precision 0.78, recall 0.21 | a strict rule (no platform words, at most 3 domains, a named standard or persona); the analyst's looser reading of "narrow workflow" labelled 33 of 40 projects narrow, so most narrow projects are not flagged |

The last two rows are a definition gap more than an error: the analyst labelled "does this project solve one concrete workflow", while the rules ask for named standards or personas. Results for these two traits describe the strict rules, and the app names them that way.
Because recall is low, a null result for these traits says little.

**Consequences in the analysis.** Human-in-the-loop is shown in the app with an "unreliable" label. Numeric-claims and real-API results are flagged as weak or near-universal. Memory and agent-implementation results are the best-supported proxies.
A larger sample with two independent labellers and untruncated text is the obvious next step; `validation_sample.py` takes the per-stratum size as an argument.
