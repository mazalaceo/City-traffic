# Declared before demand runs

ASSUMED plan, 1 January 2027. SOFTWARE TESTS only; no exam or street claim.
Real rule and timing UNKNOWN. No recommendation or congestion ranking.

1. Build PERMISSIVE, ARROW_8, ARROW_12, BAN_KEEP, BAN_REUSE. Preserve
   the nominal 90-second cycle and four-second yellows. Require unchanged
   external bytes, all other lane paths, all request rows/columns correctly
   remapped, no new signal conflict or missing yellow, every surviving
   movement green at least once. A failed structural gate stops demand.
   BAN_REUSE is a declared alias if (as expected) exclusive green is zero.
2. Before city runs, run the unchanged cut-out with the first three D and
   three N source/seed blocks below. Keep every contiguous learned visit.
   Match city source lift lanes against local continuous 300-second stops.
   Reproduction requires at least three source-positive blocks and >=80%
   lane matches in those blocks. Otherwise the cut-out cannot judge city
   congestion. Its boundary timings are deliberately unchanged from the
   earlier short_links convention. Do not tune them after seeing results.
3. City: supplied learned demand is already 26,352 cars (30%); do not
   subsample it. All five cases in each block use identical IDs, times,
   original ends, SUMO seed and driver settings. Only affected ban routes
   change. Preserve source devices and source 300-second lift setting;
   this is diagnostic reproduction, never a repair. Report collisions and
   lifts; any failure prevents a clean verdict. Run all shared checks;
   partial city recordings prevent a city-wide geometric PASS.
4. Block order alternates D and N, first (s42,day16,offset0), then
   (s7,day18,offset1000), then (s42,day20,offset2000), then the remaining
   family/day/offset combinations in fixed sorted order, alternating D/N.
   Each ban alias uses the same deterministic result, not an independent run.
   Try up to 60 matched blocks within 10,800 seconds of demand work, one
   simulation at a time; admit a block only when its measured time estimate
   fits. A run has 1190 seconds maximum. Save each result immediately.
   At least three blocks per track are necessary even for descriptive
   comparisons. Twenty independent mornings required by DECISIONS.md are
   unavailable: no acceptance or statistical confidence claim is possible.
5. Measure scheduled, entered, finished, unfinished, outside, lifts (city
   and site), continuous 300-second site stops; city and fixed original
   junction-cohort delay bounds; original left-turners' own trip-time bounds;
   affected cars' assigned detour and added neighbouring-node visits.
   Report per block, per track, and ranges. Keep unknown upper bounds infinite.
6. "Depends on the rule" is descriptive only: >=3 complete matched blocks
   per track and a metric's case ranges strictly disjoint. The same boolean
   on every observed block/case is "holds in all tested cases"; overlapping
   ranges mean CANNOT TELL, not equal. A clean causal verdict also requires
   all checks PASS, no lost/unroutable cars, and finite bounds separated in
   the same direction. Show failures and censored/null results plainly.

ASSUMED expectation: protected service removes the oncoming-gap requirement,
but costs shared green and can worsen another queue. A ban redistributes
routes and neighbouring load, with no exclusive green seconds to reuse.
Chance and boundary conditions can dominate. Expect the cut-out to fail
the city-reproduction gate and city delays to have infinite upper bounds.
Expect no defensible ranking or real-world conclusion.

ASSUMED additional functional check, declared before its runs: after city work,
send one car at a time along every surviving local path and entry lane, for
each distinct program and seeds 42, 7 and 1042. Expect every trial to enter
and finish within 600 simulated seconds, no lift or collision, no continuous
300-second stop. Require the ban to remove exactly paths using the prohibited
connection. Use the existing short_links isolation program, unchanged. This
checks possibility with one car; it cannot certify service in traffic.

VERIFIED resource interruption: the city preflight stopped at 3930 MB before
the first N ban case. Finished runs were saved. ASSUMED resource-only scheduler
change before subsequent runs: prepare routes and run each case in separate
Python processes to release memory. Keep the same recorded study.py code,
case order, all demand and simulator options, 4000 MB guard and timeouts.
Admission counts finished run time and requires the remaining part of a
matched block to fit. No outcome or safety threshold changes.
