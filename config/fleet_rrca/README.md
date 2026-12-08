# Reproduce the full-fleet investigation

The [protocol](protocol.md) defines the interventions. The [evidence report](../../evidence/full-fleet-rrca/README.md) explains their results and the scope of the policy lease. The original campaign files remain the source of native dynamics, release periods, tools, budgets and receiver behavior.

From the thesis repository root, run `python -B config/fleet_rrca/receipts.py` for the standard-library audit. It compares each historical reference, replays the native clocks and deterministic decision logic against the recorded observations, recomputes the intervention summaries and verifies the receipt hashes. This is the RRCA step on the local Forgejo runner. A fresh native trajectory replay additionally requires the [original campaign dependencies and pinned governed checkout](../governed_fleet/README.md).

```powershell
python tools/fetch_assets.py workstation-runtime.zip
python -B config/fleet_rrca/replay.py --upstream ../governed-models --runtime assets/workstation-runtime.zip
```

To repeat the final 131-system run with live Qwen inference, use a fresh output directory. A short policy lease is appropriate only for a private frozen deployment where competing publishers obey the engine transaction. The launcher creates its own deployment. The original inference workers, native schedules and receiver continue to enforce the campaign's original deadlines.

```powershell
python -B config/fleet_rrca/run.py --native leased --inference stock --upstream ../governed-models --runtime assets/workstation-runtime.zip --out ../rrca-repeat/final
python -B config/fleet_rrca/inference_only.py --source ../rrca-repeat/final --runtime assets/workstation-runtime.zip --output ../rrca-repeat/inference-only
```

The controlled sequence used `ordinary-stock-a`, `ordinary-off-a`, `leased-off-a`, `ordinary-off-b`, `leased-stock-a`, `leased-escalate-a`, `leased-escalate-b`, `leased-stock-b`, and `final`. The first two words select the native and inference options. `off` is a labeled control with no endpoint requests. Each compressed intervention in the evidence directory contains the raw per-model outputs, per-call policy timings and fleet trace. The two inference-only files carry raw replies and link to the exact final packet digest. Their records confer no action authority.

To regenerate a publication in a disposable checkout, run all named arms, the two packet controls, then `receipts.py --collect ../rrca-repeat`, `replay.py --write` with the inputs above, and `lease_tracer.py --upstream ../governed-models`. Run `contract.py` and evaluate the resulting contract with the [HMT RRCA CLI](https://github.com/CollaborativeMinD/HMT-Reverse-Root-Cause-Analysis/tree/5fabcf4fe265b68de1febc96f0f4eb030abb1bcc). The evidence directory holds the CLI's exported records and ledgers.
