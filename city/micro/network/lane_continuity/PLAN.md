# Before running any comparisons

**SOFTWARE TEST only.** VERIFIED source for the rule is TASK.md. Compare one
hour, seeds 42, 43, 44, no teleports. Same cut and identical route file on
both sides. For each movement compare the sum over those seeds (equivalent
to comparing means). Reject if 10 × after < 9 × before for ANY movement,
any new lock or any new overlapping pair in a matched seed, or the target
still needs a lane change. Check all local road pairs and the full target
chains. Count entry to the receiving road. Compare car identities, including
SUMO collisions and rectangle hits. Report between-step guesses separately.
Check stuck fronts and rings. Preserve all road turns, lanes and link counts.
Reject new short-road faults even at zero demand. Run the other automatic
checks too. Report inconclusive checks as unresolved and withhold adoption
on failures or unresolved safety checks.

ASSUMED site definition for the additional ranking is connected groups
of movements sharing a directed short interior road. Test the union of
the top ten rows and top ten sites. Target at least each group's busiest
movement and all top ten rows. Use all visits to the complete approaches
and exits of the affected junctions, at planned departure seconds as a
proxy for arrival at the cut. No demand sampling. No extra time to drain.

ASSUMED expectation before testing is that redirecting individual links
will clear the targeted lane gaps but can move the gap elsewhere, create
merging conflicts or reduce service. Expect some rejections, especially
on short chains with opposing turns, and inconclusive blocked-turn checks
where little traffic queues. No presumption that a quieter run is better.

## Independent rerun

VERIFIED rule from TASK.md and the original plan above. Apply exactly
the same thresholds, cuts, trips, target ranks and seeds. Check all
before and after files afresh. Also show how many official movements
remain per site, even when the target passes. Keep the checks for
displaced faults, lost incoming lanes and unresolved safety evidence.

ASSUMED expectation before rerunning. Expect the same demand, all 66
run counts and the same five target passes, with no installation.
Check that directly against the previous tables. Investigate differences
even if the decision is unchanged. Expect repeated visits to need a
separate check of the car IDs and the interpretation of arrival times.

## Speed safeguard before the corrected comparisons

VERIFIED from comparing the two finished cut-outs for each original
trial. The converter increased the first internal lane's speed for
one replacement at each of sites 3, 4, 6, 7, 8, 9, 10 and 11.
The curve can also lower it. Preserve the lower of the two values.
Keep the same lane choices and conflicts. Repeat the after runs on
every changed net with exactly the same scheduled visits and seeds
as the fresh controls. Verify any reused net and route file byte for
byte. Repeat every check on the changed runs. Apply the original rule
and all adoption checks above. No tuning by simulated flow.

ASSUMED expectation. The structural changes should be identical, and
holding down internal speeds may change throughput, collisions, queue
heads and service. Expect at least one of these to change. Expect no
adoption given residual gaps and unresolved or failed checks.
