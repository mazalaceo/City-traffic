# Results

**VERIFIED SOFTWARE TESTS**, from `evidence/runs/*.json`. These are not
traffic observations in Ulaanbaatar. No simulation here has passed an exam.
All programme timings and study screens are ASSUMED, fixed in PLAN.md.

Completed 89/160 planned simulations; 71 missing. City matrix: **INCOMPLETE**. No city-wide all-programme conclusion is established.
Complete matched groups: cut-out 20/20; city 2/20.
N cut-out baseline reproductions: 10; gate: PASS.

Learning days in each family are related. Seeds and demand families remain separate.
No independent-morning confidence range or acceptance verdict is available.

## Evidence and safety

REPORTED: 51 current-light claims (2022–2025) plus one removed-light claim.
MAPPED candidate coordinates and ASSUMED match confidence are in `evidence/audit.csv`.
The Хайлааст match remains likely; programme and west-side interpretation remain UNKNOWN.
Available passing isolated checks: 7/7 (17 movements each); current byte proofs: 6/6.
The byte proof whitelists one junction type,
17 signal references and one added controller; no road/lane/speed/turn geometry is changed.
ASSUMED minimum clearance is 6 s (equal uses 6.5 s nominal), yellow 4 s, cycle 90 s. Clearance is a moving-car
screen, not a guarantee that a blocked junction empties. Programmes are not recommended.

The clock check found unequal realised greens in the original nominally equal version.
Its 14 cut-out results are retained in retired_equal, excluded from these comparisons.
The correction uses 12 s equal greens and assigns the spare half-second to clearing.
This technical correction followed initial demand tests; PLAN.md preserves that exception.

## Completed matched comparisons

Delay intervals below bound mean scheduled-car delay within the 5399 s horizon.
The ratio range uses new lower / baseline upper through new upper / baseline lower.
Eventual upper delay is unbounded when unfinished or lifted cars exist.
Absolute city/crossing-cohort bounds, unfinished and lifted shares, internal long waits
and through demand/service are tabulated in `evidence/measures.csv`. Individual lane
locations and car identifiers remain in each completed run's JSON.

| Scope | Family/day | Programme | Here lifts before→after | Here >=300 s before→after | Nearby lifts before→after | Delay ratio bounds | Main service min ratio | Failed screens |
|---|---|---|---:|---:|---:|---|---:|---|
| cut | N_s42/16 | permissive | 2→0 | 2→0 | 2→0 | 1.509–1.652 | 1.000 | observed_city_delay |
| cut | N_s42/16 | protected | 2→0 | 2→0 | 2→19 | 20.075–22.825 | 0.726 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/16 | equal | 2→0 | 2→0 | 2→19 | 20.473–23.170 | 0.724 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/17 | permissive | 4→0 | 5→0 | 4→0 | 1.569–1.879 | 1.000 | observed_city_delay |
| cut | N_s42/17 | protected | 4→0 | 5→0 | 4→24 | 19.058–23.802 | 0.718 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/17 | equal | 4→0 | 5→0 | 4→23 | 18.227–22.884 | 0.736 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/18 | permissive | 2→0 | 2→0 | 2→0 | 1.756–1.927 | 1.000 | observed_city_delay |
| cut | N_s42/18 | protected | 2→0 | 2→0 | 2→19 | 21.150–23.980 | 0.693 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/18 | equal | 2→0 | 2→0 | 2→21 | 20.278–23.114 | 0.728 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/19 | permissive | 4→0 | 7→0 | 4→0 | 2.007–2.373 | 1.000 | observed_city_delay |
| cut | N_s42/19 | protected | 4→0 | 7→0 | 4→17 | 18.008–21.933 | 0.710 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/19 | equal | 4→0 | 7→0 | 4→23 | 17.311–21.362 | 0.723 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/20 | permissive | 4→0 | 4→0 | 4→0 | 1.634–1.962 | 1.000 | observed_city_delay |
| cut | N_s42/20 | protected | 4→0 | 4→0 | 4→18 | 20.320–25.108 | 0.709 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s42/20 | equal | 4→0 | 4→0 | 4→21 | 19.353–24.158 | 0.726 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/16 | permissive | 5→0 | 6→0 | 5→1 | 1.178–1.452 | 1.000 | new_long_stop_lanes;observed_city_delay |
| cut | N_s7/16 | protected | 5→0 | 6→0 | 5→25 | 15.276–19.031 | 0.674 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/16 | equal | 5→0 | 6→0 | 5→20 | 14.496–17.905 | 0.712 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/17 | permissive | 5→0 | 7→0 | 5→0 | 1.049–1.226 | 1.000 | none; acceptance unavailable |
| cut | N_s7/17 | protected | 5→0 | 7→0 | 5→18 | 12.807–15.407 | 0.682 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/17 | equal | 5→0 | 7→0 | 5→22 | 12.586–15.223 | 0.712 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/18 | permissive | 5→0 | 8→0 | 5→0 | 1.036–1.269 | 1.000 | observed_city_delay |
| cut | N_s7/18 | protected | 5→0 | 8→0 | 5→17 | 15.989–20.067 | 0.691 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/18 | equal | 5→0 | 8→0 | 5→25 | 15.382–19.701 | 0.713 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/19 | permissive | 7→0 | 9→0 | 7→0 | 0.897–1.165 | 1.000 | none; acceptance unavailable |
| cut | N_s7/19 | protected | 7→0 | 9→0 | 7→23 | 14.476–19.491 | 0.658 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/19 | equal | 7→0 | 9→0 | 7→27 | 13.359–18.187 | 0.707 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/20 | permissive | 2→0 | 2→0 | 2→0 | 1.697–1.936 | 1.000 | observed_city_delay |
| cut | N_s7/20 | protected | 2→0 | 2→0 | 2→21 | 20.654–24.208 | 0.651 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | N_s7/20 | equal | 2→0 | 2→0 | 2→23 | 19.506–23.122 | 0.706 | new_long_stop_lanes;unfinished;main_service;observed_city_delay |
| cut | D_s42/16 | permissive | 0→0 | 0→0 | 0→0 | 1.376–1.376 | 1.000 | observed_city_delay |
| cut | D_s42/16 | protected | 0→0 | 0→0 | 0→0 | 10.000–10.000 | 1.000 | observed_city_delay |
| cut | D_s42/16 | equal | 0→0 | 0→0 | 0→0 | 9.462–9.462 | 1.000 | observed_city_delay |
| cut | D_s42/17 | permissive | 0→0 | 0→0 | 0→0 | 1.481–1.481 | 1.000 | observed_city_delay |
| cut | D_s42/17 | protected | 0→0 | 0→0 | 0→0 | 10.317–10.317 | 1.000 | observed_city_delay |
| cut | D_s42/17 | equal | 0→0 | 0→0 | 0→0 | 9.546–9.546 | 1.000 | observed_city_delay |
| cut | D_s42/18 | permissive | 0→0 | 0→0 | 0→0 | 1.170–1.170 | 1.000 | none; acceptance unavailable |
| cut | D_s42/18 | protected | 0→0 | 0→0 | 0→0 | 9.802–9.802 | 1.000 | observed_city_delay |
| cut | D_s42/18 | equal | 0→0 | 0→0 | 0→0 | 8.112–8.112 | 1.000 | observed_city_delay |
| cut | D_s42/19 | permissive | 0→0 | 0→0 | 0→0 | 1.303–1.303 | 1.000 | observed_city_delay |
| cut | D_s42/19 | protected | 0→0 | 0→0 | 0→0 | 10.278–10.278 | 1.000 | observed_city_delay |
| cut | D_s42/19 | equal | 0→0 | 0→0 | 0→0 | 9.243–9.243 | 1.000 | observed_city_delay |
| cut | D_s42/20 | permissive | 0→0 | 0→0 | 0→0 | 0.885–0.885 | 1.000 | none; acceptance unavailable |
| cut | D_s42/20 | protected | 0→0 | 0→0 | 0→0 | 7.624–7.624 | 1.000 | observed_city_delay |
| cut | D_s42/20 | equal | 0→0 | 0→0 | 0→0 | 6.431–6.431 | 1.000 | observed_city_delay |
| cut | D_s7/16 | permissive | 0→0 | 0→0 | 0→0 | 1.088–1.088 | 1.000 | none; acceptance unavailable |
| cut | D_s7/16 | protected | 0→0 | 0→0 | 0→2 | 8.060–8.155 | 1.000 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/16 | equal | 0→0 | 0→0 | 0→1 | 7.383–7.435 | 0.998 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/17 | permissive | 0→0 | 0→0 | 0→0 | 1.366–1.366 | 1.000 | observed_city_delay |
| cut | D_s7/17 | protected | 0→0 | 0→0 | 0→0 | 9.708–9.708 | 1.000 | observed_city_delay |
| cut | D_s7/17 | equal | 0→0 | 0→0 | 0→1 | 8.432–8.489 | 0.998 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/18 | permissive | 0→0 | 0→0 | 0→0 | 1.137–1.137 | 1.000 | none; acceptance unavailable |
| cut | D_s7/18 | protected | 0→0 | 0→0 | 0→1 | 9.241–9.291 | 1.000 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/18 | equal | 0→0 | 0→0 | 0→1 | 8.956–9.010 | 0.998 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/19 | permissive | 0→0 | 0→0 | 0→0 | 1.597–1.597 | 1.000 | observed_city_delay |
| cut | D_s7/19 | protected | 0→0 | 0→0 | 0→0 | 10.584–10.584 | 1.000 | observed_city_delay |
| cut | D_s7/19 | equal | 0→0 | 0→0 | 0→2 | 10.276–10.411 | 0.996 | new_long_stop_lanes;observed_city_delay |
| cut | D_s7/20 | permissive | 1→0 | 1→0 | 1→0 | 0.969–1.009 | 1.000 | none; acceptance unavailable |
| cut | D_s7/20 | protected | 1→0 | 1→0 | 1→0 | 6.686–6.963 | 1.000 | observed_city_delay |
| cut | D_s7/20 | equal | 1→0 | 1→0 | 1→0 | 6.821–7.103 | 1.000 | observed_city_delay |
| city | N_s42/16 | permissive | 2→0 | 2→0 | 2→0 | 0.900–0.990 | 1.000 | none; acceptance unavailable |
| city | N_s42/16 | protected | 2→0 | 2→0 | 2→18 | 1.125–1.278 | 0.670 | new_long_stop_lanes;unfinished;main_service |
| city | N_s42/16 | equal | 2→0 | 2→0 | 2→19 | 1.111–1.254 | 0.739 | new_long_stop_lanes;unfinished;main_service |
| city | N_s7/16 | permissive | 6→0 | 8→0 | 6→0 | 0.875–0.987 | 1.000 | none; acceptance unavailable |
| city | N_s7/16 | protected | 6→0 | 8→0 | 6→21 | 1.120–1.326 | 0.669 | new_long_stop_lanes;unfinished;main_service |
| city | N_s7/16 | equal | 6→0 | 8→0 | 6→21 | 1.066–1.251 | 0.700 | new_long_stop_lanes;unfinished;main_service |

## What holds across programmes

cut: 60/60 programme/morning pairs meet both local-event screens;
53/60 fail at least one full diagnostic screen.
These counts describe completed groups only; inspect each programme and family above.

city: 6/6 programme/morning pairs meet both local-event screens;
4/6 fail at least one full diagnostic screen.
These counts describe completed groups only; inspect each programme and family above.

## Limitations and unfinished work

The primary matrix does not include the optional yielding-west-right demand sensitivity;
only its safety and isolated movement checks were run. Its physical approach is UNKNOWN.
Cut-out entries use learned visits with recorded boundary times; lane, entry speed and
open boundary queues are ASSUMED. These visits are not the original full-city arrivals
under each new programme, and omitted single-edge fragments contain no local turn.
The existing 300 s teleport option was reproduced unchanged to expose lifts, not as a repair.
A successful reduced-demand software screen would still be experimental and would not
validate this city simulation. No traffic counts or exam data were used.
Missing runs are listed in coverage.csv. The runner enforces the persisted experiment budget
and refuses stale fingerprints. The extra chance1000/chance2000 seed repeats were not run.
A complete independent-morning exam remains unavailable.
