# Generalized Mission Assurance with AI/ML

**GMA-APS-TRANSFER-001** · [Research thesis (PDF)](docs/thesis.pdf) · [Benchmark artifacts](https://github.com/CollaborativeMinD/Generalized-Mission-Assurance-AI-ML/releases/tag/v1.0.0) · [Cite this release](CITATION.cff)

Can a frozen learner carry a forecast of pressure and safety margins to a new substrate while the receiving system retains authority over every action? This thesis tests that question in a progressing MuJoCo plant and a PostgreSQL document-retrieval workload. A learner forecasts or proposes. The receiver checks the evidence, the current state and the deadline before it acts.

| Measured result | Scope |
|---|---|
| **1,071 / 1,071 releases under 25 ms**, median **10.30 ms** | Seven ordinary fixtures in the workstation promotion run. The control loop stayed on the workstation while Pi-03 served read-only DuckDB queries. |
| **6,520 / 6,520 exact GraphBrain task outcomes** | Across five simulated years, the structured ladder completed **4,195** required document chains and deferred at the correct stage on **2,325** unresolved tasks. |
| **36.6% lower summed client active time** | The structured ladder accumulated 13,901 s over 40,187 model attempts. Standalone 8B accumulated 21,917 s over 27,702 attempts on the same ordinary workload. These are client intervals; energy and GPU compute were not metered by this comparison. |

## Audit a Claim

Page 15 of the thesis gives the route from a claim to its first record. The paths below are relative to the full restore. The portable checkout also exposes the headline timing and task records through `python restore.py`.

| Question | First record to open after restore |
|---|---|
| Which deployment met 25 ms across 1,071 releases? | `workstation/README.md` → `Three-Tier-Workstation/promotion-evidence.zip` → `default1/freeze.json`. The seven named journals contain scheduled release and finish times. |
| What law was fitted, and when was it frozen? | `hmt-flat/docs/APS-Triple.md`, then the freeze in `hmt-flat/var/aps-triple-structured/`. |
| What did the learner observe when the geometry cue was issued? | `hmt-flat/var/three-view-e2e-extracted/native-body-inputs.json`. |
| What did the three views predict for one episode? | `hmt-flat/var/three-view-e2e-extracted/joined-evidence.json`, followed by the admitted simulation responses. |
| Why did the coordinator acquire another view? | `hmt-flat/var/aps-coordinator-attention/` and the paired first-divergence study. |
| Did a correct terminal action conceal a bad proposal? | `hmt-flat/var/aps-tool-trajectory-qualified/` pairs the native reply with the independent gate. |
| What changed while Qwen answered? | `progressing-plant/boundary-measurements/tick-29-progressing.json` and its paired paused journal. |
| Which loop missed its initial target? | `progressing-plant/measurements/verified.json` contains stage and inter-actuation timing. |
| Was a document correct for its request and date? | `var/graphbrain-study/five-year-level5-run/2027/workload.json`, that year's corpus and the associated PostgreSQL read receipt. |
| Why did a task escalate, defer or enter quarantine? | `var/graphbrain-study/five-year-capability/events.sqlite` contains the packet digests, model legs and terminal outcomes. Open `quarantine.json` beside it. |
| Did the structured ladder recover after the restored endpoint missed its deadline? | The [GraphBrain endpoint replay](evidence/graphbrain-endpoint-rrca/README.md) pairs all 370 affected tasks and the 50-task sequential schedule with their original journals. |
| Where does the 36.6% come from? | `var/graphbrain-study/five-year-capability/scores.json` → `ladder.contract.normal.active_s` and `independent.contract["qwen3:8b"].active_s`. |
| Which model and policy produced a measurement? | The stage's protocol and freeze, `MODEL-INDEX.json`, and the path-to-hash mapping in `MANIFEST.json`. |

## Replay from a clean clone

With Python 3.11 or later, run these commands from the repository root. They use only the standard library.

```sh
python restore.py
python replay.py frozen
```

The first command verifies the committed capsule and restores its four files under `.review/`. The second recomputes each release interval, checks every observed terminal disposition and stage against the frozen workload, and recomputes the active-time ratio from the sealed score counters. The source hashes live in `.review/sources.json`. Local Forgejo runs these commands and the [full-fleet RRCA receipt check](evidence/full-fleet-rrca/README.md) on push. The same projection can be rebuilt from a full restore with [the extraction script](tools/build_review.py).

### Full evidence replay on Windows

Use 64-bit Windows, CPython 3.14.3 and 3.13.17 through the Python launcher. The release capsule preserves 25,632 logical files, including the frozen model replies, Python dependencies, PostgreSQL image, database dump and original replay programs. Four multi-gigabyte Ollama weight layers are omitted; their identities and original digests are recorded in the [capsule inventory](docs/capsule-inventory.json). Use a short destination path and allow about 30 GB for extraction and the disposable database.

```powershell
py -3.14 tools/fetch_assets.py thesis-replay.zip
py -3.14 restore.py assets/thesis-replay.zip C:/aps-replay
py -3.14 C:/aps-replay/replay.py graph
py -3.14 C:/aps-replay/replay.py progressing-plant
```

`graph` uses Docker with Linux containers to restore the archived database into a disposable PostgreSQL instance, verify the graph chains and exercise an admissible read. `progressing-plant` re-integrates the frozen workstation trajectories with their recorded replies. Both run with Ollama stopped and Pi-03 disconnected. The restored edition's README describes additional physics, diagnostic and historical stages.

Fresh supervisory inference requires Ollama and the model digests pinned by the chosen experiment. The current default uses Qwen3 0.6B, 1.7B and 4B-Instruct. Repeating the service-load timing experiment also requires the workstation endpoints and a read-only DuckDB worker serving 40 queries/s on forge-pi-03 or an equivalently documented deployment. Performance measurements apply to the tested hardware and load.

## Rust monitor experiment

The selectable Rust monitor validates canonical heartbeat values while Python retains the evidence encoder. Across 128 matched plant samples, the complete sample digests agreed. With DuckDB at 40 queries/s, heartbeat p95 moved from 20.45 to 19.12 ms. Control-response p95 was 18.95 ms with Python and 18.99 ms with Rust. The timely-offer challenge executed in one of two Rust blocks and neither Python block. The workstation kept the Python default. [Parity receipt](docs/rust-evidence/parity.json) · [Four-block measurements](docs/rust-evidence/summary.json)

```sh
python tools/fetch_assets.py workstation-runtime.zip workstation-evidence.zip aps_canonical.pyd
```

The ZIPs retain their measured layout. The separate `.pyd` is the same binary embedded in the runtime and targets 64-bit Windows CPython 3.14 with the GIL. For a source build, use MSVC build tools on x64 Windows, set `PYO3_PYTHON` to the CPython 3.14 interpreter, enter `native/` and run `cargo build --release --locked`. Rust 1.100.1, the MSVC target, PyO3 0.27.2 and the dependency graph are pinned. From that directory, run `python verify_build.py target/release/aps_canonical.dll --output aps_canonical.pyd`. The verifier normalizes the COFF and debug timestamps and CodeView identifier, then requires the SHA-256 of the entire image to match the sealed binary. A fresh workstation build passed this check; its unmodified machine-code section already matched. [Rust source](native/src/lib.rs) · [Release checksums](SHA256SUMS.txt)
