# Governed fleet experiment

Each computational model in the governed catalog is a separate simulated system. An episode calls the signed, ordinary Python operation 18 times on its own 80–120 ms schedule. The observer issues one time-limited supervisory packet at tick 2. Native ticks continue while that packet waits for an inference worker and while Ollama generates replies. The receiver compares a returned proposal with the current observation and time before applying it. Model code executes locally. Commands affect only this experiment's input schedule.

The [frozen profiles](profiles.json) bind each subject to its source and policy digests, prior telemetry, public operation, input pairs, observation field, scale, and period. Calibration starts with the repository's reviewed fixture and selects a policy-accepted perturbation that changes an output. The tracking tolerance is half the observed calibration change. This deliberately creates a falsifiable workload-tracking requirement. It is an experimental tolerance. Profiles retain the model's native quantities and carry the source margin separately when one exists.

The disturbance schedule uses ticks 2–6 modulo 8. Recovery restores reference forcing for two subsequent ticks. The two-layer temperature step, Kalman update, consensus state update, and both volley-successor instances carry prior native outputs into the next call. The remaining subjects advance through clocked, changing inputs to their ordinary function. A memoryless formula has an execution trajectory in this experiment; its formula alone defines no physical plant dynamics. A critical input supplied by another model is identified in the receiving ledger.

### Observer and receiver

The tracking lane is `1 − excursion / tolerance`. For categorical or structural observations the metric is a discrete change. Where the native adapter supplies a signed margin, the observer takes the minimum of that margin and the tracking lane. It retains the underlying values. The resulting combined lane is a campaign gate. Its magnitude depends on the chosen native scale. A negative value remains visible when the normalized pressure sent to cognition is clipped to [0,1].

The observer integrates exposure and recoverable debt using elapsed workstation time, the current sample, a pressure safe band of 0.75, and dissipation of 0.25 per second. Three consecutive beyond-boundary or dependency-unavailable ticks trigger deterministic recovery. An admitted restoration proposal can start recovery sooner. A successful receipt authorizes only the named input-profile decision. Subsequent native values show what actually happened under recovery.

The campaign imports the published workstation capsule's `study/supervisor.py` and `harness/gated/temporal.py` after verifying the archive digest. Its supervisor constructs the native tool catalog, makes real Ollama requests, parses a single bounded proposal, and escalates in 0.6B → 1.7B → 4B-Instruct order. It permits three attempts per tier. The overall 1.15 s offer lifetime includes client queueing. The receiver uses the thesis strict deadline comparison and rechecks the currently allowed decision, dependency and episode scope. The deadline, input profiles, fallback and two-worker fleet scheduler are specific to this experiment. The archived learner was neither fitted nor benchmarked for forecast transfer in this study.

### Fleet and timing

The isolated arm runs one system at a time. The concurrent arm runs cohorts of up to eight systems. The full-fleet arm starts all 131 system clocks behind a common barrier. The three arms use the same two-worker limit, profiles, native periods, receiver policy, and model digests. Inference requests have individual budgets from issuance. The worker limit governs the client queue; server concurrency and GPU scheduling belong to Ollama. This is a single workstation run in fixed arm order, with shared caches and other host activity. Arm differences are descriptive.

The fleet observer samples host CPU, available RAM, active system IDs, waiting and running inference IDs, minimum observed system margin and latest tick slack about every 50 ms. Worker pressure is (waiting + running) / 2. Its signed capacity margin, IPD and debt form the fleet APS trace. The feeder edge goes from native Little's Law queue length to the hardware backlog input in whole items, rounding upward. The isolated consumer reads the matching tick from the previously executed producer. In the concurrent arms it reads the latest available sample and gates it on age. An absent or stale dependency closes the mission proposal gate and remains visible.

The 1.15 s budget expired during model loading in an initial cold pilot. All reported arms preloaded the pinned models. A pilot also identified a queue-unit mismatch; the final edge consumes the model's **backlog in items**, with both producer and consumer receipts retained. Following the first two arms, any tier lacking a server reply for a particular model receives that model's isolated packet in an independent measurement. These probes have no authority. They precede the full-fleet arm and are reported separately. A timed-out client attempt may leave work at the server. Client timing and returned Ollama counters are the available measurements.

### Reproduce

Use the [governed-models repository](https://github.com/CollaborativeMinD/Policy-as-Code-Governed-Model-Families/tree/0e0c5e1ec57477ead771fadbec80eebbeaf145e1) at the pinned commit. Use Python with SymPy and psutil installed. Fetch the thesis runtime from the thesis repository root with `python tools/fetch_assets.py workstation-runtime.zip`. The audit requires the archive and the governed source checkout. It needs neither Ollama nor a GPU.

```powershell
python -B config/governed_fleet/audit.py --out evidence/governed-fleet --upstream ../governed-models --runtime assets/workstation-runtime.zip
```

Fresh execution requires local Ollama on port 11434 with the three exact digests in the published manifest. Use a fresh destination directory. The first command runs the two matched arms and non-actuating coverage probes. The second runs the barrier-released fleet. The audit recomputes the native trajectories, deterministic decisions, model custody, timing bounds, and aggregate metrics using the recorded inference replies. The full-fleet launcher captures the host fingerprint in `workstation.json` when a run has no earlier capture.

```powershell
python -B config/governed_fleet/campaign.py --out ../fleet-repeat --upstream ../governed-models --runtime assets/workstation-runtime.zip
python -B config/governed_fleet/full_fleet.py --out ../fleet-repeat --upstream ../governed-models --runtime assets/workstation-runtime.zip
python -B config/governed_fleet/audit.py --write --out ../fleet-repeat --upstream ../governed-models --runtime assets/workstation-runtime.zip
```
