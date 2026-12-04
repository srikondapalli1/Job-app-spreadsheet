# Hackathon Evidence Lab (v2)

Auditable dataset and statistics on 105 Devpost hackathons (44 finance, 61 agent-focused; 23,376 projects). Built to answer which kinds of projects win, how crowded each kind is, and where evidence of a problem exists but hackathon projects do not.
It reports uncertainty, leave-one-event-out stability and calibration checks, and it separates market evidence from hackathon crowding.

- Open `app/index.html` (works from a local file) for the interactive workbench: project map, cluster lift with intervals, same-event winner comparisons, combinations, events, opportunities, the event analyzer and the audit.
- `docs/METHODOLOGY.md`: every analytical choice and its limits. `docs/DATA_AUDIT.md`: v1 vs v2. `docs/DATA_DICTIONARY.md`: columns. `docs/VALIDATION.md`: proxy checks.
- `data/`: events, projects (`projects.jsonl.gz`), features, results (`data/results/*.csv`), evidence registry.
- `legacy/`: the v1 scripts and outputs (kept; `analysis_v1_replication.py` re-tests its claims).

## Re-running (needs network only for steps 1-2; responses are cached)
```
python src/collect_events.py; python src/probe_galleries.py; python src/select_events.py
python src/collect_projects.py --events; python src/collect_projects.py --details
python src/build_dataset.py; python src/features.py; python src/embed_listing.py
python src/analysis_clusters.py; python src/analysis_features.py; python src/analysis_combos.py
python src/analysis_v1_replication.py; python src/analysis_events.py; python src/opportunities.py
python src/selfcheck.py; python src/validation_sample.py 20; python src/validation_score.py
python src/analyzer.py analyzer_configs/agentic_finance_hack_2026-12-05.json
python src/build_app.py
```
`analysis_features.py` takes about 25 minutes (many regressions).

## Analyzer for another event
Copy `analyzer_configs/agentic_finance_hack_2026-12-05.json`, change `theme`, `sponsors`, `sponsor_aliases`, `tracks`, `hours`, and add `criteria` only if the event publishes them. Output: `analyzer_out/<name>.md` and `.json`.

## Reading results
`supported` needs exact and bootstrap intervals excluding 1, q < 0.10, stability when any one event is removed, and no event supplying 60% of the winners. Most clusters and traits are `uncertain` or too small to test; that is the finding, not a failure of the pipeline.
