# RRCA investigation

INVESTIGATION_COMPLETE / SOLUTION_CANDIDATE_APPLIED. Verified repair: True.

Submitted records; no admission authority.

    {
      "contract": {
        "schema_version": "1.0",
        "incident_id": "FleetNativeOverruns",
        "scope": "Native timing repair; inference contention is a measured residual.",
        "environment": "workstation",
        "as_of": "2026-12-08T22:57:07.973600+00:00",
        "max_age_seconds": 86400,
        "observation": "2351 native ticks late and zero admissions in the published full-fleet arm.",
        "audit": {
          "model": {
            "statement": "131 independent clocks contend for synchronous policy reads and two asynchronous inference workers.",
            "state": "supported",
            "evidence_refs": [
              "W_pre_offer",
              "W_queue_isolation"
            ]
          },
          "necessary_conditions": {
            "statement": "Native calls require the bound policy and input checks. Admission requires a live current offer before its deadline.",
            "state": "supported",
            "evidence_refs": [
              "W_custody",
              "W_authority"
            ]
          },
          "falsification": {
            "statement": "Suppressing inference alone would remove native misses if inference were their sole cause. Restoring ordinary reads tests reversibility.",
            "state": "supported",
            "evidence_refs": [
              "W_remove_cognition",
              "W_restore_read"
            ]
          },
          "contradictions": {
            "statement": "A native timing repair leaves a large inference queue. Correct native outputs can coexist with zero admitted actions.",
            "state": "supported",
            "evidence_refs": [
              "W_restore_cognition",
              "W_queue_isolation",
              "W_custody"
            ]
          },
          "source_integrity": {
            "statement": "Host-side measurements are tied to actual policy, model and packet identities and replayed independently of endpoint output generation.",
            "state": "supported",
            "evidence_refs": [
              "W_custody",
              "W_authority"
            ]
          },
          "model_domain": "Frozen private signed deploy on this Windows workstation; monotonic seconds, relative deadlines.",
          "assumptions": [
            "No out-of-band writer to the private deployment",
            "Fixed profile, issue tick, warm weights and receiver policy"
          ],
          "hypotheses": [
            {
              "id": "H_read",
              "explanation": "Repeated synchronous policy resolution delays native work.",
              "necessary_conditions": [
                "Concurrent ordinary calls",
                "Resolution inside the tick budget"
              ],
              "falsifier": "Epoch lease fails to reduce native misses and read time",
              "discriminating_test": "Remove and restore read path under zero inference; restore stock cognition.",
              "evidence_refs": []
            },
            {
              "id": "H_queue",
              "explanation": "Burst demand exceeds timely service from two workers.",
              "necessary_conditions": [
                "Concurrent offers",
                "Finite shared service"
              ],
              "falsifier": "Same packets and deadline succeed equally in burst and one-at-a-time conditions",
              "discriminating_test": "Replay matched final packets with native clocks removed.",
              "evidence_refs": []
            }
          ],
          "source_motivation": "documented",
          "motivation_basis": "User requested an evidence-bounded repair and publication."
        },
        "symptom_node": "late_ticks",
        "nodes": [
          "in_tick_policy_read",
          "late_ticks"
        ],
        "edges": [
          {
            "id": "E_read",
            "upstream": "in_tick_policy_read",
            "downstream": "late_ticks",
            "explanation": "Repeated signed reads on the ordinary path delay completion of concurrent ticks.",
            "deletion": "remove_read",
            "restoration": "restore_read",
            "control": "remove_cognition",
            "compensation": "restore_cognition"
          }
        ],
        "boundary": {
          "kind": "architecture",
          "node": "in_tick_policy_read",
          "reason": "The experiment isolated the combined signed read path. Its internal lock, filesystem and scheduling fractions are unresolved.",
          "evidence_refs": [
            "W_remove_read",
            "W_restore_read"
          ]
        },
        "gates": [
          {
            "id": "pre_offer",
            "requirement": "R_native_timing",
            "expected": "overrun predates inference",
            "mechanism": "summary.json#published-before"
          },
          {
            "id": "remove_read",
            "requirement": "R_native_timing",
            "expected": "both read time and native misses fall",
            "mechanism": "summary.json#leased-off-a"
          },
          {
            "id": "restore_read",
            "requirement": "R_native_timing",
            "expected": "native misses and read time return",
            "mechanism": "summary.json#ordinary-off-b"
          },
          {
            "id": "remove_cognition",
            "requirement": "R_native_timing",
            "expected": "ordinary native overruns persist without inference",
            "mechanism": "summary.json#ordinary-off-a"
          },
          {
            "id": "restore_cognition",
            "requirement": "R_native_timing",
            "expected": "native improvement persists under live cognition",
            "mechanism": "summary.json#final"
          },
          {
            "id": "queue_isolation",
            "requirement": "R_native_timing",
            "expected": "matched packet burst loses proposals without native clocks",
            "mechanism": "summary.json#inference-only-burst"
          },
          {
            "id": "custody",
            "requirement": "R_native_timing",
            "expected": "same inputs and receiver verified by native replay",
            "mechanism": "native-replay.json"
          },
          {
            "id": "authority",
            "requirement": "R_native_timing",
            "expected": "writer excluded and next epoch observed, unsigned input and invalid argument denied",
            "mechanism": "lease-tracer.json"
          }
        ],
        "evidence": [
          {
            "id": "W_pre_offer",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#published-before",
            "content": "{\"actual\":\"overrun predates inference\",\"gate_id\":\"pre_offer\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "b3f6f811c15d16f1013832df85fc77b8df96f0b83dc4cc8ce751047d27c3f873"
          },
          {
            "id": "W_remove_read",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#leased-off-a",
            "content": "{\"actual\":\"both read time and native misses fall\",\"gate_id\":\"remove_read\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "0c507898d7274f45a57b60164e1dd81386fd0c474495b5babc142265ae50c33b"
          },
          {
            "id": "W_restore_read",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#ordinary-off-b",
            "content": "{\"actual\":\"native misses and read time return\",\"gate_id\":\"restore_read\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "e31ae71850b21b0d35a24fd87f29863788734f71beb8f06172ed5efd971e8882"
          },
          {
            "id": "W_remove_cognition",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#ordinary-off-a",
            "content": "{\"actual\":\"ordinary native overruns persist without inference\",\"gate_id\":\"remove_cognition\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "052f0406388d40b55e652498c872d564eb72f172f49b6aaf343a76dad1b13f51"
          },
          {
            "id": "W_restore_cognition",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#final",
            "content": "{\"actual\":\"native improvement persists under live cognition\",\"gate_id\":\"restore_cognition\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "6233c278230b6cc328bea217804db295002138742cb9f4d5662b5752a9976ecf"
          },
          {
            "id": "W_queue_isolation",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "summary.json#inference-only-burst",
            "content": "{\"actual\":\"matched packet burst loses proposals without native clocks\",\"gate_id\":\"queue_isolation\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "3d80e5fdfca3eb012334424e4d4a60745b4fa65f9ceeedb910917637d28b665a"
          },
          {
            "id": "W_custody",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "native-replay.json",
            "content": "{\"actual\":\"same inputs and receiver verified by native replay\",\"gate_id\":\"custody\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "f911112db9cbbd1156895d964ad409dee7d37119b831194c125fc4671fca1f2f"
          },
          {
            "id": "W_authority",
            "baseline": "frozen-profile-barrier-interventions",
            "environment": "workstation",
            "captured_at": "2026-12-08T22:57:07.973600+00:00",
            "source_ref": "lease-tracer.json",
            "content": "{\"actual\":\"writer excluded and next epoch observed, unsigned input and invalid argument denied\",\"gate_id\":\"authority\",\"method\":\"executed\",\"producer\":\"config/fleet_rrca/contract.py\",\"run_id\":\"full_fleet_rrca\"}",
            "sha256": "a936ce25cbdbbc67fc47746e9524ec2d97773b517343beded41907c5d855fbe7"
          }
        ],
        "tasks": [
          {
            "id": "NativeRepair",
            "baseline": "frozen-profile-barrier-interventions",
            "completed_at": "2026-12-08T22:57:07.973600+00:00",
            "required_gates": [
              "pre_offer",
              "remove_read",
              "restore_read",
              "remove_cognition",
              "restore_cognition",
              "queue_isolation",
              "custody",
              "authority"
            ],
            "evidence_refs": [
              "W_pre_offer",
              "W_remove_read",
              "W_restore_read",
              "W_remove_cognition",
              "W_restore_cognition",
              "W_queue_isolation",
              "W_custody",
              "W_authority"
            ]
          }
        ],
        "final_gates": [
          "pre_offer",
          "remove_read",
          "restore_read",
          "remove_cognition",
          "restore_cognition",
          "queue_isolation",
          "custody",
          "authority"
        ],
        "repair": {
          "description": "Verify and bind one exclusive private read epoch before the 131-clock barrier.",
          "applied": true,
          "authorized": true,
          "authority_ref": "User-authorized full-fleet RRCA and repair",
          "expected_epoch": 149510775610811,
          "observed_epoch": 149510775610811,
          "baseline": "frozen-profile-barrier-interventions",
          "regression_gates": [
            "pre_offer",
            "remove_read",
            "restore_read",
            "remove_cognition",
            "restore_cognition",
            "queue_isolation",
            "custody",
            "authority"
          ]
        },
        "supervised": false,
        "attestations": [],
        "escalation_condition": "Timely cognition for all 131 requires a separately qualified change to capacity, workload or scheduling.",
        "limitations": [
          "Verification covers the native repair and custody gates. Fleet-wide timely cognition remains unresolved.",
          "No promise of zero late ticks in future runs.",
          "Workstation interventions are repeated fixed-order observations."
        ]
      },
      "assessment": {
        "schema_version": "1.0",
        "input_digest": "271bdce02efefda9d91cc3d132802e1000e2727be2cf6142183c98a7360bdd6b",
        "investigation_state": "INVESTIGATION_COMPLETE",
        "remediation_state": "SOLUTION_CANDIDATE_APPLIED",
        "verified_repair": true,
        "findings": [],
        "evidence_checks": [
          {
            "id": "W_pre_offer",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "pre_offer",
              "actual": "overrun predates inference",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_remove_read",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "remove_read",
              "actual": "both read time and native misses fall",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_restore_read",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "restore_read",
              "actual": "native misses and read time return",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_remove_cognition",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "remove_cognition",
              "actual": "ordinary native overruns persist without inference",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_restore_cognition",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "restore_cognition",
              "actual": "native improvement persists under live cognition",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_queue_isolation",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "queue_isolation",
              "actual": "matched packet burst loses proposals without native clocks",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_custody",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "custody",
              "actual": "same inputs and receiver verified by native replay",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          },
          {
            "id": "W_authority",
            "reason": "USABLE_SUBMITTED_WITNESS",
            "witness": {
              "gate_id": "authority",
              "actual": "writer excluded and next epoch observed, unsigned input and invalid argument denied",
              "method": "executed",
              "producer": "config/fleet_rrca/contract.py",
              "run_id": "full_fleet_rrca"
            }
          }
        ],
        "gate_results": [
          {
            "task": "NativeRepair",
            "gate_id": "authority",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "custody",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "pre_offer",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "queue_isolation",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "remove_cognition",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "remove_read",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "restore_cognition",
            "status": "PASS"
          },
          {
            "task": "NativeRepair",
            "gate_id": "restore_read",
            "status": "PASS"
          }
        ],
        "reached_nodes": [
          "in_tick_policy_read",
          "late_ticks"
        ],
        "admission_authorized": false,
        "security_certification": false,
        "evidence_basis": "submitted_record_consistency",
        "limitations": [
          "Verification covers the native repair and custody gates. Fleet-wide timely cognition remains unresolved.",
          "No promise of zero late ticks in future runs.",
          "Workstation interventions are repeated fixed-order observations."
        ]
      }
    }