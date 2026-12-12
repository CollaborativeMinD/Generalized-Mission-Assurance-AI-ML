# GraphBrain endpoint replay

The December 5, 2026 investigation traced 370 structured deadline stops from a fresh restore of the four-tier PACE-T ladder. A second symptom appeared on the frozen, one-task-at-a-time schedule. The restore returned zero exact outcomes in each 25-task arm. These measurements cover the incident cohort across five simulated years. The original five-year study scored 6,520 ordinary tasks per arm.

| Population | Original | Failed restore | Repaired endpoint |
|---|---:|---:|---:|
| Exact terminal disposition and lookup stage on 370 affected structured tasks | 370 | 0 | 370 |
| Exact structured outcomes on the fixed sequential schedule | 25/25 | 0/25 | 25/25 |
| Exact raw outcomes on the same schedule | 8/25 | 0/25 | 7/25 |
| Sequential runner loads completed / started | 162/162 | 1/48 | 156/156 |
| Median completed sequential runner load | 1.007 s | 30.893 s | 1.006 s |

## Reproduce the endpoint comparison

Removing the populated CUDA driver cache caused six of six fixed requests to time out. Restoring it returned six of six replies within the same deadline. An empty writable cache returned one of six. Neutral preparation with concurrent requests still left four affected packets timing out. The final experiment deployed 37 previously qualified CUDA modules to a fresh writable cache before each of four scored phases. The [driver manifest](driver-manifest.json) identifies the workstation binaries and each compiled module. The live runs used Ollama 0.40.16 on an RTX 4070. All four phases finished with identical module hashes. Each reached model generated fresh replies under the original three-attempt ceiling and ten-second per-rung inference budget.

The affected ladder trajectories ended with 176 documents and 194 required deferrals, each at its original terminal stage. A separate direct replay forced all 370 packets onto the rung where each had stopped. All 451 native requests returned metered replies. Thirty-nine direct lookups exhausted their semantic retries, allowing the end-to-end ladder to escalate. The deadline check runs after inference and before database lookup. Eighteen successful direct retrievals exceeded ten seconds of total leg time including database processing.

The failed 4B queue also logged a CUDA out-of-memory error. Two of its 53 structured stops began before the outage, three overlapped the runner failure and 48 began during subsequent loads. Under the repair, replaying the same 892-entry mixed queue yielded zero ordinary deadline stops on either arm. The failed queue had recorded 53 structured and 483 raw. The historical traces support this chronology. They lack per-request GPU allocation records for individual attribution.

One raw task accounts for the remaining sequential difference. On simulated-year 2031 task 307, the 8B load took 8.90 seconds. Its first proposal arrived at 9.88 seconds and failed the policy check. The correction reached the existing deadline. The original task had deferred correctly. Across the full sequential schedule, 25 structured and 24 raw terminal labels matched. HMT-RRCA passed all 17 structured incident gates. The additional gate requiring complete raw terminal parity failed.

## Verify the public records

From the repository root, run the standard-library check with Python 3.11 or later.

~~~sh
python evidence/graphbrain-endpoint-rrca/verify.py
~~~

[affected.tsv](affected.tsv) pairs the three terminal dispositions and stages for each incident, with the frozen packet digest and fresh direct-rung meters. [timing.tsv](timing.tsv) retains the original 50-task order and wall times. [receipt.json](receipt.json) records the source journal hashes, model and workload pins, cache reversal, mixed-queue transitions, and RRCA gate results. The check recomputes the counts from these projections. Repeating live inference requires the pinned workstation runtime, model weights, database and workload.
