# Governed-model fleet on the thesis workstation harness

The [full-fleet RRCA](full-fleet-rrca/README.md) follows the original experiment with controlled interventions, a native timing repair, and a 131-system rerun.

All 131 computational models from the governed catalog ran in three scheduling conditions. Every model's native output changed in every arm, and every model advanced at least one tick while its supervisory request was outstanding. At full concurrency the fleet observer sampled **131 active systems and 127 waiting for an inference worker**. All 2,358 scheduled model calls in that arm eventually completed. Seven finished within their native tick budget.

| Workstation measurement | Isolated | Cohorts of up to 8 | All 131 together |
| --- | ---: | ---: | ---: |
| System episodes | 131 | 131 | 131 |
| Native ticks | 2,358 | 2,358 | 2,358 |
| Native ticks finishing late | 1 | 0 | 2,351 |
| Median client inference queue wait | 0.06 ms | 1,117 ms | 1,154 ms |
| Supervisory requests returning a valid proposal | 131 | 30 | 2 |
| Proposals admitted by the receiver | 31 | 15 | 0 |
| Proposals rejected on current state | 100 | 14 | 1 |
| Late or unavailable at the receiver | 0 | 102 | 130 |
| Deterministic recovery triggers | 315 | 331 | 339 |

The same two inference workers served all three arms. Each offer had 1,150 ms from issuance to receiver admission. In isolation, all proposals returned in time, but 100 no longer matched the decision allowed by the current state. In the full fleet, the median wait for a worker exceeded the offer lifetime, and native execution also missed its schedule. These measurements include host scheduling, policy lookup, model execution, and shared inference. The experiment does not apportion the misses among them.

### Follow one system

The [model index](governed-fleet/model-index.json) maps each catalog ID to a named directory and reports per-arm outcomes and SLM coverage. The governed repository's additional base metadata contract has no computational trajectory. It is outside this 131-system population.

- The [thermal model's isolated episode](governed-fleet/thermal_margin/isolated.json) binds the source and signed policy revision, input and output at every tick, native and tracking margins, exposure, recoverable debt, packet, raw SLM attempts, and receiver disposition. Its [cohort](governed-fleet/thermal_margin/concurrent.json) and [full-fleet](governed-fleet/thermal_margin/full-fleet.json) ledgers use the same profile.
- The [queue consumer](governed-fleet/queue_margin/full-fleet.json) records the producer epoch, source tick, backlog in items, age, and freshness gate on each available dependency. Its source is the [Little's Law model](governed-fleet/littles_law_queue/full-fleet.json). The audit follows this edge across the two ledgers.
- The [fleet traces](governed-fleet/fleet) record sampled worker demand, signed capacity margin, exposure, recoverable debt, available RAM, CPU use, active IDs, and native timing slack on the same workstation clock. A tick finishing late and an offer expiring are separate events.

### Read the SLM evidence

Each arm receipt has per-tier attempts, replies, valid tool proposals, client time, token counts, and server durations. Raw attempts retain the Qwen tag, packet digest, timestamps, reply, and parse result. Each named model has genuine replies from all three pinned Qwen tiers across the experiment, including separately labeled coverage probes. A natural ladder ends as soon as a proposal parses or the request expires. Probe replies have no receiver authority.

| Qwen tier | Isolated attempts / replies | Cohort attempts / replies | Full-fleet attempts / replies | Additional probe attempts / replies |
| --- | ---: | ---: | ---: | ---: |
| 0.6B | 391 / 391 | 197 / 133 | 33 / 10 | 0 / 0 |
| 1.7B | 131 / 131 | 36 / 28 | 2 / 1 | 2 / 2 |
| 4B-Instruct | 1 / 1 | 0 / 0 | 0 / 0 | 130 / 130 |

The [recomputed summary](governed-fleet/summary.json) also gives valid proposals, per-tier median attempt latency and server decode throughput. A client timeout can end without server counters. The [workstation record](governed-fleet/workstation.json) identifies the tested host. These are fixed-order, warm-start measurements on one workstation, with one episode per model per arm. The native call periods and workload tolerances are experimental settings. They describe neither a deployed fleet nor a new held-out forecast-transfer result.

### Reproduce and verify

The [campaign harness and run instructions](../config/governed_fleet/README.md) identify the published thesis runtime, governed source commit, model digests, native input adapters, and sign conventions. The [main manifest](governed-fleet/manifest.json) and [barrier-run manifest](governed-fleet/full-fleet-manifest.json) bind those inputs to the runs. The [digest index](governed-fleet/ledger-sha256.json) covers all 524 per-model ledgers, three fleet traces, two run manifests, and the workstation record.

The offline audit re-executed **7,074 native ticks**, checked the packet ownership and observed policy revision in every episode, reparsed retained replies, and recomputed admission, fallback, timing, and SLM aggregates. Five deliberate substitutions against the isolated queue receipt were rejected: a different packet owner, an unrelated producer epoch, an altered native output, an incorrect attempt packet digest, and a changed tier count.
