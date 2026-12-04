# Data dictionary

All files are under `data/`. Everything is produced by `src/` scripts from cached Devpost HTML; nothing is typed in by hand except the evidence registry (`evidence.json`) and the hypothesis lists in `analysis_combos.py` and `opportunities.py`.

## `events.json` / `events.csv` (one row per event, 105)
| field | meaning | source / derivation |
|---|---|---|
| slug, title, url, start, end, dates_text | identity and dates | Devpost listing API + event page |
| group | `finance` or `agent` | selection rule in `select_events.py`, reason in `select_reason` |
| api_registrations, participants_page | registrants | API / event page |
| n_listed | projects in the gallery | gallery pages (all pages) |
| n_badges, n_prize_winners, n_placement_winners, n_overall_winners, n_minor_only | winner counts by tier | `outcomes.py` applied to gallery award strings |
| outcome_status | `results_marked`, `only_minor_marks`, `unknown_not_announced`, `unknown_unmarked`, `no_projects` | marks + API `winners_announced` |
| prize_rate, any_badge_rate | share of listed projects with a prize / any badge | computed |
| criteria, criteria_profile, has_criteria, has_criteria_weights | published judging criteria; share of weight by innovation / technical / impact / design / presentation / sponsor technology | event page `#judging-criteria` |
| prizes, prize_slots_listed, n_prizes_listed | prize list with amounts and winner counts | event page |
| sponsors, judges, requirements, overview | sponsor logos (alt text), judges, rules text, description | event page |

## `projects.jsonl.gz` (one row per listed project, 23,376)
| field | meaning |
|---|---|
| pid, event, group, url, title, tagline, gallery_rank, team_size_gallery | gallery listing |
| any_badge, tier (0-3), tier_name, prize, placement, overall, awards, sponsor_prizes | outcome fields from award strings; `overall` = main-judge overall prize, `sponsor_prizes` listed separately |
| event_status, outcome_label | `unknown`, `confirmed_non_winner` (event marked results and this project has no ribbon), `winner_minor`, `winner_named`, `winner_placement` |
| detail_fetched, sampling_prob | whether the full page was collected; inclusion probability for sampled non-winners (winners are 1) |
| description, sections, fields | full text; sections by author headings; `fields` maps problem / solution / technical / challenges / accomplishments / learned / next |
| built_with, links, video, team_size, n_images, likes, desc_words, other_submissions | project-page metadata |

## `features.csv.gz` (one row per listed project; text-derived columns only for full-text rows)
| group | columns | meaning |
|---|---|---|
| keys | pid, event, group, title, url, tier, prize, placement, overall, any_badge, outcome_label, event_status, detail, sampling_prob | as above |
| listing tags | `domn_*`, `techn_*` | problem-domain and technical-approach tags from title + tagline (all projects) |
| full-text tags | `dom_*`, `tech_*` | same vocabularies over full text and built-with tags (full-text rows) |
| specificity | n_domains, broad_terms, std_entities, has_persona, scope_broad, scope_narrow, specific_problem, generic_problem | see METHODOLOGY section 6 |
| agentic | agentic_tagline, agentic_impl, agentic_impl_evidence, agent_washing | agent claims vs implementation evidence |
| other traits | persistent_memory, human_in_loop (unreliable, see VALIDATION), real_api, multimodal, uses_sponsor_tech, has_numeric_claims, user_facing_ui | rule-based proxies |
| effort | n_built_with, n_tech_tags, n_ext_apis, n_images, desc_words, team_size, likes, has_video, has_repo, has_live_demo | counts and artefact flags |
| derived | target_user, target_users_all, models_used, n_sponsor_hits | rule-derived descriptors |

## `results/`
| file | content |
|---|---|
| cluster_lift.csv, cluster_trend.csv | per-cluster observed / expected / lift / intervals / labels for three outcomes; 2025 vs 2026 share |
| feature_lift.csv | lift per trait, length-adjusted and unadjusted (`length_adjusted`) |
| feature_assoc_fe.csv | event fixed-effect logistic odds ratios; models `event_FE`, `event_FE+length`, `event_FE+category_FE+length` |
| tech_vs_problem_auc.csv | leave-one-event-out AUC by feature family |
| criteria_metaregression.csv | per-event log RR vs criteria emphasis |
| combos_prespecified.csv, combos_grid.csv | six hypotheses; exploratory domain × approach grid |
| v1_replication.csv | v1 cluster claims re-estimated under v2 definitions |
| event_compare.csv, domain_trend.csv | per-event trait odds; domain share by year |
| opportunities.json | candidates with probes, sources, scores |
| selfcheck.csv, validation.csv | null calibration; proxy validation |

Lift columns: `O` observed winners, `E` expected winners, `SIR` = O/E, `ci_lo/ci_hi` exact Poisson, `boot_lo/boot_hi` event bootstrap, `p_perm` stratified permutation p, `q_fdr` Benjamini-Hochberg within the family, `loeo_min/max` range of lift when each event is left out, `top_event_share_of_O` largest event's share of observed winners, `meta_*` random-effects pooled risk ratio across events, `SIR_shrunk` empirical-Bayes estimate, `evidence` label.
