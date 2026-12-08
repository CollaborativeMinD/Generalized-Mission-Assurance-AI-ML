# Full-fleet reverse root-cause analysis

**All 2,358 native ticks met their original deadlines in the final 131-system run. The receiver admitted zero proposals.** Synchronous policy resolution accounted for most of the native timing loss in the controls. A separate burst of 131 offers exhausted the two inference workers' ability to return timely proposals. The native repair brought the workload to the inference queue more promptly.

| Workstation measurement | Published full fleet | Final repaired full fleet |
| --- | ---: | ---: |
| Native ticks finishing late / 2,358 | 2,351 | 0 |
| Median native start lag | 1,463 ms | 0.76 ms |
| Median native tick work | 219 ms | 0.099 ms |
| Median wait for an inference worker | 1,154 ms | 1,191 ms |
| Offers already expired at worker pickup / 131 | 104 | 121 |
| Valid proposals returned | 2 | 2 |
| Proposals admitted on current state | 0 | 0 |

Each named model directory has a `before.json` with the published path, commit and SHA-256, and an `after.json` with the complete new trajectory, native observations, SLM attempts, current-state decision and recovery ledger. For example, follow the queue consumer from its [before pointer](queue_margin/before.json) to its [original receipt](../governed-fleet/queue_margin/full-fleet.json) and [new receipt](queue_margin/after.json). The [fleet trace](fleet.json), [epoch receipt](epoch.json), [arm summary](summary.json), and [file digests](sha256.json) cover the shared infrastructure.

## Native tick overruns

In the original arm, 252 ticks had missed their release deadline before any system issued its first inference offer. Removing inference from the reproduced workload still left 2,346 late ticks. The median ordinary policy read took 163 ms, longer than every native period in the experiment. This measures the combined wait and work inside policy resolution. It does not apportion that time among the global transaction lock, filesystem, verification and host scheduler.

| Intervention, all 131 systems | Late native ticks | Median policy read |
| --- | ---: | ---: |
| Ordinary policy reads, stock live inference | 2,344 | 174.35 ms |
| Ordinary reads, live inference removed | 2,346 | 163.02 ms |
| Leased signed policies, live inference removed | 0 | 0.0019 ms |
| Ordinary reads restored, live inference removed | 2,348 | 151.74 ms |
| Leased policies, stock live inference, two comparison runs | 6 and 2 | 0.0019 and 0.0022 ms |
| Leased policies, stock live inference, final run | 0 | 0.0022 ms |

The repair moves repeated signed reads outside the tick loop for this frozen experimental deployment. Before releasing the barrier, the launcher holds the policy engine's publisher transaction, performs strict verification for all 131 model revisions, and binds each verified policy to its owner. The original public functions still validate their inputs and execute on every tick. The transaction covers the whole run. Acquisition and verification took 0.647 s in the final arm, outside the native clocks; this startup cost belongs in any end-to-end deployment estimate. A [separate tracer](lease-tracer.json) exercised a blocked publisher, revision visibility after release, native argument rejection, and denial of a tampered signed policy even with a valid prior revision. A hot-reloading deployment requires its own synchronization and revocation design.

## Inference contention

Fresh inference on the **same 131 final packets with native clocks removed** yielded two valid proposals when offers arrived in the recorded burst. Issuing those packets one at a time yielded 123. In the burst, 115 offers expired before pickup. In the one-at-a-time control, all reached a worker before expiry. Both used the original 1.15 s deadline for each packet, the same two-worker limit, identical packet bytes, the original three-tier supervisor, and warm weights. The one-at-a-time control takes longer overall and has no receiver authority.

A retry experiment kept the first two attempts and skipped a third only after two identical invalid responses on the same packet and tier. In two full-fleet runs it skipped one retry and zero retries, respectively. It produced one and zero proposals, with zero admissions in both runs. The final rerun uses the original supervisor. No timing budget, admission gate, tier, or worker limit was relaxed.

The final Qwen 0.6B tier made 14 attempts and received six replies, all invalid as tool proposals. The 1.7B tier made two attempts and returned two valid proposals. Both failed current-state revalidation. No offer reached the 4B tier. Per-model receipts distinguish client attempts, returned server counters, and queue expiries. Fleet-wide timely cognition remains an open capacity and scheduling requirement.

## Qualification and scope

The [native replay](native-replay.json) recomputed 23,580 ticks across the original run and nine new full-fleet arms, including the final rerun. It checked model identity, signed revision, native result, queue dependency, actual reply parsing, deadline, receiver decision, and fallback. The [HMT RRCA assessment](assessment/report.md) verifies the bounded native repair. Its [SQLite ledgers](assessment/ledgers.sqlite) and [input contract](contract.json) are included. Timing applies to this workstation and these runs. The reports preserve residual misses and run-order effects.

The [protocol and reproduction instructions](../../config/fleet_rrca/README.md) distinguish the workstation native replay from the local Forgejo receipt gate. The [release](https://github.com/CollaborativeMinD/Generalized-Mission-Assurance-AI-ML/releases/tag/v1.0.0) carries the before-and-after bundle and a public receipt for the Forgejo run at the published commit.
