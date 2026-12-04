# Data audit: v1 pipeline and what changed in v2

## v1 pipeline (kept in `legacy/`)
| aspect | v1 | problem |
|---|---|---|
| events | 25 hand-picked finance events | selection by judgement; no agent events; no record of why each was chosen |
| projects | 3,128 listed; full text for winners and part of non-winners | description depth differed between winners and non-winners |
| winner definition | any Devpost "Winner" ribbon (93 projects) | included credits, swag and participation awards; sponsor prizes mixed with main placements |
| unmarked events | projects counted as non-winners | events that never announced winners made their projects "losers" |
| clustering text | title + tagline + description snippets | embedding quality differed between winners and non-winners |
| statistics | cluster win rate vs overall rate, bootstrap CI | ignored event size and prize count; one event with 40 credit "winners" could drive a cluster |
| combinations, opportunities | keyword counts, hand-written | no uncertainty, no negative-space separation |

## v2 data layer
| aspect | v2 |
|---|---|
| events | 105: 44 finance (v1's 25 + 19 found by search or added by rule) and 61 agent-focused, each with a recorded selection reason |
| coverage | every project in every selected gallery (23,376); full pages for all winner-badge projects (99.9%) and all or a seeded sample of non-winners (6,179 pages) |
| outcomes | four tiers, overall vs sponsor/track scope kept separate, minor awards separate, `sampling_prob` stored |
| event status | `results_marked` / `only_minor_marks` / `unknown_not_announced` / `unknown_unmarked` / `no_projects`; unknown outcomes are never losers |
| fields | see `DATA_DICTIONARY.md`; missing values are blank and counted in `data/coverage.json` |
| reproducibility | every HTTP response cached (git-ignored); `src/` re-runs the parsers offline |

## Requested fields and what exists
| field | status |
|---|---|
| project name, URL, full description | native |
| problem, solution, technical implementation, challenges | native only as the author's headings (73-78% of pages) |
| tech, models, APIs | native `built_with` tags (99% of full pages); models and APIs extracted by rule |
| target user, industry, workflow | not native; derived by rule and unvalidated |
| sponsor integrations | partly native (sponsor logos on about half of event pages), matched by name |
| event name and date, award, placement | native |
| judging criteria | published for 98% of events, weights for 34% |
| team size | native on project pages |
| prizes, rules | native for most events; the Dec 5 2026 event itself publishes none |

## Known gaps
- 12 events (4,781 PayPal-event projects plus others, 5,136 projects) never announced winners: crowding data only.
- Non-winner full text is a sample for large events; full-text analyses re-weight.
- Judge identities are listed for most events but scores are never public.
- Only Devpost: Kaggle, Lablab, ETHGlobal, Slack-only and invite-only events are absent.
