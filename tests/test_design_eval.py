"""Synthetic-only T350 tests; no model, probe, or evaluation run is executed.

All model/sandbox fields are type-level fixtures, never evaluation evidence.
"""

import base64
import copy
import os
import importlib.util
import json
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
RUN_PATH = ROOT / "skills/helix-design/evals/run.py"
SPEC = importlib.util.spec_from_file_location("design_eval_run", RUN_PATH)
ev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ev)

H = lambda value: ev.sha256_bytes(str(value).encode("utf-8"))
A = "a" * 64
B = "b" * 64
NOW = "2026-12-31T00:00:00Z"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


def ref(name, path):
    return {"version": "2.0", "path": str(path), "sha256": ev.sha256_file(path)}


def manifest(phase="pilot", rivals=2):
    briefs = ["B1", "B9"] if phase == "pilot" else [f"B{i}" for i in range(1, 11)]
    runs = 1 if phase == "pilot" else 3
    rival_ids = ["frontend-design", "impeccable", "taste-skill"][:rivals]
    participants = [{
        "participant_id": "helix-design", "role": "candidate", "skill_name": "helix-design",
        "source": "git_checkout", "version": "2.0", "source_revision": "fixture-revision",
        "package_sha256": H("helix-design"), "evals_excluded": True,
        "availability": "included", "exclusion_reason": None,
    }]
    for rival in rival_ids:
        participants.append({
            "participant_id": rival, "role": "rival", "skill_name": rival,
            "source": "installed", "version": "1.0", "source_revision": None,
            "package_sha256": H(rival), "evals_excluded": True,
            "availability": "included", "exclusion_reason": None,
        })
    excluded = [] if rivals == 3 else [{
        "participant_id": "taste-skill", "reason": "No identifiable runnable copy in fixture",
        "availability": "excluded_unidentifiable",
    }]
    return {
        "schema_version": "1.0", "kind": "phase_manifest", "phase": phase,
        "phase_id": f"fixture-{phase}", "created_at": NOW,
        "result_dir": f"skills/helix-design/evals/results/{phase}/2026-12-31-fixture-{phase}",
        "rubric": ref("rubric", ROOT / "skills/helix-design/evals/rubric.md"),
        "briefs": ref("briefs", ROOT / "skills/helix-design/evals/briefs.md"),
        "slop_check": ref("slop", ROOT / "skills/helix-design/slop-check.md") | {"tell_ids": list(range(1, 27))},
        "floor": ref("floor", ROOT / "skills/helix-design/floor.md"),
        "participants": participants, "included_rivals": rival_ids,
        "excluded_participants": excluded,
        "models": {
            "generation": {"model": "fixture-model", "effort": "high", "context_window": 4096, "seed_policy": "record_or_null"},
            "judge": {"model": "fixture-model", "effort": "high", "context_window": 4096, "seed_policy": "record_or_null"},
        },
        "judge_policy": {
            "judge_slots": 2, "fresh_context_per_judgment": True,
            "independent_of_generation": True, "order_swapped": True, "invalid_retry_limit": 1,
            "disagreement_policy": "deterministic_v2: retain J1,J2,ADJ; trigger ADJ on craft mean diff >1.0, tell diff>=3, any floor list diff, any fidelity item/met-total-count/pin_drift diff, fidelity percent diff >10 points, or any diversity axis/brief_forced_axes diff; no-ADJ scalar mean of J1/J2; ADJ full metric authoritative; categorical/pin_drift require equality or ADJ; unresolved invalid/unverified blocker",
        },
        "expected_counts": ev.calculate_expected_counts(briefs, runs, rivals),
        "frozen": True, "frozen_at": NOW,
        "clarification_answers": {brief: [] for brief in briefs},
        "limitations": ["Unit fixture only; not an evaluation run"],
        "producer": {"kind": "implementation_helper", "name": "fixture", "thread_id": None, "version": "1"},
        "generation_policy": {
            "adapter": "warp_spawn", "network_mode_default": "enabled",
            "offline_designation": {"participant_id": "helix-design", "brief_id": "B1", "run_index": 1},
            "offline_enforcement_requirement": "verified_sandbox_preserving_river_control_plane_denying_egress_web_search_or_blocked_environment",
        },
    }


def scores(percent=100, pin_drift=False, tells=1, floor=0, craft=4, unique="same"):
    fraction = Fraction(str(percent)) / 100
    total = fraction.denominator
    met = fraction.numerator
    constraint_items = [{"id": f"c{i}", "met": i < met} for i in range(total)]
    must_show_items = [{"id": f"m{i}", "met": i < met} for i in range(total)]
    return {
        "tells": {"count": tells, "tell_ids": list(range(1, tells + 1)), "justified_ids": [], "notes": "fixture"},
        "floor": {"violations": floor, "failed_items": [f"floor-{i}" for i in range(floor)],
                  "unverified_items": [], "helper_report_sha256": A, "notes": "fixture"},
        "fidelity": {"percent": percent, "constraints_met": met, "constraints_total": total,
                     "must_show_met": met, "must_show_total": total, "pin_drift": pin_drift,
                     "notes": "fixture", "constraints": constraint_items,
                     "must_show": must_show_items},
        "craft": {"type_pairing": craft, "spacing_system": craft, "state_design": craft,
                  "microcopy": craft, "memorable_detail": craft, "notes": "fixture"},
        "diversity_axes": {"base": unique, "type": unique, "color_logic": unique,
                           "layout": unique, "material": unique, "first_viewport": unique,
                           "brief_forced_axes": [], "notes": "fixture"},
    }


def write_structured_probes(root, m, gen, *, environment_id="synthetic-fixture-sandbox-env"):
    environment = {"environment_id": environment_id,
                   "mechanism": gen["execution"]["network"]["mechanism"],
                   "mechanism_version": "synthetic-fixture-v1"}
    binding = ev.probe_run_binding(m, gen)
    artifacts = {}
    for field, kind in (("probe", "offline_egress_probe"),
                        ("control_plane_probe", "river_control_plane_probe")):
        if kind == "offline_egress_probe":
            results = {name: {"attempted": True, "outcome": "denied",
                              "evidence": {"type": "text", "content": "synthetic structured unit fixture"}}
                       for name in ("outbound_model_tool_egress", "web_search", "web_fetch")}
        else:
            results = {name: {"attempted": True, "outcome": "available",
                              "evidence": {"type": "text", "content": "synthetic structured unit fixture"}}
                       for name in ("thread_spawn_result", "tool_transport")}
        record = {"schema_version": "1.0", "kind": kind,
                  "probe_id": f"{kind}-{gen['generation_id']}", "observed_at": NOW,
                  "run": binding, "run_sha256": ev.sha256_json(binding),
                  "environment": environment, "environment_sha256": ev.sha256_json(environment),
                  "results": results}
        path = root / "probes" / f"{gen['generation_id']}-{kind}.json"
        ev.write_json(path, record)
        artifacts[field] = ev._artifact(path, root)
    return artifacts


def generation(m, participant, brief, run=1, mode=None):
    generation_id = f"g-{participant}-{brief}-{run}"
    participant_record = next(item for item in m["participants"] if item["participant_id"] == participant)
    brief_text = ev.frozen_brief_texts(m)[brief]
    designated = m["generation_policy"]["offline_designation"] == {
        "participant_id": participant, "brief_id": brief, "run_index": run}
    mode = mode or ("disabled" if designated else "enabled")
    artifact = {"path": "fixture-probe.json", "sha256": H("probe"), "bytes": 2} if mode == "disabled" else None
    return {
        "schema_version": "1.0", "kind": "generation", "generation_id": generation_id,
        "phase": m["phase"], "phase_id": m["phase_id"], "brief_id": brief,
        "brief_text": brief_text, "brief_text_sha256": ev.sha256_bytes(brief_text.encode("utf-8")),
        "participant_id": participant, "run_index": run,
        "context": {"fresh_river_thread": True, "thread_id": f"thread-{generation_id}", "cwd": "fixture-cwd",
                    "prompt_sha256": H(f"prompt-{generation_id}"), "prompt_leakage_check": "pass",
                    "prior_outputs_visible": False, "other_briefs_visible": False,
                    "inherited_instructions_sha256": None},
        "skill": {"name": participant_record["skill_name"], "source": participant_record["source"],
                  "version": participant_record["version"], "source_revision": participant_record["source_revision"],
                  "package_sha256": participant_record["package_sha256"], "evals_excluded": participant_record["evals_excluded"]},
        "execution": {"mechanism": "river_native_delegation", "adapter": "warp_spawn",
                      "model": "fixture-model", "effort": "high", "context_window": 4096, "seed": None,
                      "network": {"mode": mode, "bundled_references_only": mode == "disabled",
                                  "probe": artifact, "mechanism": "linux_network_namespace" if mode == "disabled" else None,
                                  "control_plane_probe": artifact, "blocked_reason": "no sandbox" if mode == "blocked_environment" else None},
                      "clarification_answers": [], "clarification_answers_sha256": ev.sha256_json([]),
                      "started_at": NOW, "ended_at": NOW, "runtime_status": "completed"},
        "output": {"dir": "fixture-output", "entry_point": "index.html",
                   "files_manifest": {"path": "fixture-files.json", "sha256": H(f"files-{generation_id}")},
                   "sha256": H(f"output-{generation_id}")},
        "reference_trace": {"required": participant == "helix-design", "path": None, "sha256": None,
                            "status": "pending" if participant == "helix-design" else "not_applicable"},
        "offline_bundled_run": designated and mode == "disabled", "limitations": ["unit fixture"],
        "producer": {"kind": "model_execution", "name": "fixture", "thread_id": f"thread-{generation_id}", "version": None},
    }


def judgment(m, jid, label="O1", slot="J1", values=None):
    return {
        "schema_version": "1.0", "kind": "judgment", "judgment_id": jid,
        "phase": m["phase"], "phase_id": m["phase_id"], "brief_id": "B1", "judge_slot": slot,
        "judge_id": f"judge-{jid}", "judge_thread_id": f"jthread-{jid}", "packet_sha256": H(f"packet-{label}"),
        "rubric_version": "2.0", "rubric_sha256": m["rubric"]["sha256"],
        "judge_model": "fixture-model", "judge_effort": "high", "judge_context_window": 4096,
        "fresh_context": True, "independent_of_generation": True, "sealed_key_accessed": False,
        "judgment_type": "metric", "status": "valid", "invalid_reason": None, "frozen_at": None,
        "metric": {"label": label, "scores": copy.deepcopy(values or scores())}, "producer": {
            "kind": "model_execution", "name": "fixture-judge", "thread_id": f"jthread-{jid}", "version": None},
        "adjudication_triggers": [],
    }


def pair_judgment(m, jid, pair_id, slot, order, first, second, decision="first", status="valid"):
    return {
        "schema_version": "1.0", "kind": "judgment", "judgment_id": jid,
        "phase": m["phase"], "phase_id": m["phase_id"], "brief_id": "B1", "judge_slot": slot,
        "judge_id": f"judge-{jid}", "judge_thread_id": f"jthread-{jid}", "packet_sha256": H(pair_id),
        "rubric_version": "2.0", "rubric_sha256": m["rubric"]["sha256"],
        "judge_model": "fixture-model", "judge_effort": "high", "judge_context_window": 4096,
        "fresh_context": True, "independent_of_generation": True, "sealed_key_accessed": False,
        "judgment_type": "pairwise", "status": status,
        "invalid_reason": "judge_error" if status == "invalid" else None, "frozen_at": None,
        "pairwise": {"pair_id": pair_id, "order": order, "first_label": first, "second_label": second,
                     "decision": decision, "criterion": "brief_fit_and_craft", "rationale": "fixture"},
        "producer": {"kind": "model_execution", "name": "fixture-judge", "thread_id": f"jthread-{jid}", "version": None},
        "adjudication_triggers": [],
    }


def trace(m, gen, scores_value=None):
    return {
        "schema_version": "1.0", "kind": "transfer_trace", "trace_id": f"trace-{gen['generation_id']}",
        "generation_id": gen["generation_id"], "phase": m["phase"], "phase_id": m["phase_id"],
        "brief_id": gen["brief_id"], "authored_at": NOW,
        "routing": {"design_problem": "fixture", "medium": "web", "requires_live_web": False,
                    "bundled_references_only": gen["execution"]["network"]["bundled_references_only"]},
        "reference_ids": ["fixture-reference"],
        "inspected_evidence": [{"reference_id": "fixture-reference", "evidence_type": "inspected_artifact",
                                "source": "fixture", "observation": "observable fixture choice"}],
        "observed_choices": [{"reference_id": "fixture-reference", "observable_choice": "spacing", "evidence": "fixture"}],
        "transferred_decisions": [{"reference_id": "fixture-reference", "transferred_decision": "spacing",
                                   "applied_in_output": "fixture", "rationale": "fixture", "verification": "fixture"}],
        "same_content_alternative": {"description": "alternative", "shared_content": ["same task"],
                                     "difference": "layout", "why_not_chosen": "fixture", "evidence_path": None},
        "render_critique": {"inspected_at": NOW, "screenshot_refs": ["desktop-first"], "findings": ["fixture"],
                            "issues_fixed": [], "remaining_limits": []},
        "network": {"mode": gen["execution"]["network"]["mode"] if gen["execution"]["network"]["mode"] != "blocked_environment" else "disabled",
                    "bundled_references_used": gen["execution"]["network"]["bundled_references_only"],
                    "live_web_used": False, "probe": gen["execution"]["network"]["probe"]},
        "limitations": ["unit fixture"],
        "helper_validation": {"status": "pass", "errors": [], "validated_at": NOW},
        "producer": {"kind": "model_execution", "name": "fixture-generator", "thread_id": gen["context"]["thread_id"], "version": None},
    }


def audit(m, gen, trace_hash):
    return {
        "schema_version": "1.0", "kind": "trace_audit", "audit_id": f"audit-{gen['generation_id']}",
        "trace_id": f"trace-{gen['generation_id']}", "trace_sha256": trace_hash,
        "generation_id": gen["generation_id"], "phase": m["phase"], "phase_id": m["phase_id"],
        "brief_id": gen["brief_id"], "auditor_thread_id": f"auditor-{gen['generation_id']}",
        "auditor_model": "fixture-model", "auditor_effort": "high", "auditor_context_window": 4096,
        "fresh_context": True, "post_unblinding": True, "audited_at": NOW, "status": "pass",
        "checks": {name: "pass" if name != "offline_bundled_only" or gen["offline_bundled_run"] else "not_applicable"
                   for name in ("reference_ids_exist", "evidence_labels_honest", "observations_match_references",
                                "decisions_present_in_output", "alternative_same_content", "critique_matches_captures",
                                "no_blind_copying", "network_mode_accurate", "offline_bundled_only")},
        "findings": [], "limitations": ["unit fixture"],
        "producer": {"kind": "model_execution", "name": "fixture-auditor", "thread_id": f"auditor-{gen['generation_id']}", "version": None},
    }


class SchemaAndCountTests(unittest.TestCase):
    def test_authoritative_rubric_and_schema_are_valid(self):
        root = json.loads((ROOT / "skills/helix-design/evals/manifest.schema.json").read_text())
        self.assertEqual(len(root["oneOf"]), 15)
        rubric = (ROOT / "skills/helix-design/evals/rubric.md").read_text()
        self.assertIn("90", rubric)
        self.assertIn("120", rubric)
        self.assertIn("not a verdict", rubric)
        self.assertNotIn("For one judge slot, if the two orders favor the same output, that slot's verdict is that output; if the two orders disagree, that slot's verdict is `loss`", rubric)

    def test_pilot_and_full_participant_parametric_counts(self):
        self.assertEqual(ev.calculate_expected_counts(["B1", "B9"], 1, 2)["expected_outputs"], 6)
        self.assertEqual(ev.calculate_expected_counts(["B1", "B9"], 1, 3)["expected_outputs"], 8)
        full2 = ev.calculate_expected_counts([f"B{i}" for i in range(1, 11)], 3, 2)
        full3 = ev.calculate_expected_counts([f"B{i}" for i in range(1, 11)], 3, 3)
        self.assertEqual((full2["expected_outputs"], full2["expected_pairwise_judgments"], full2["expected_base_metric_judgments"]), (90, 240, 180))
        self.assertEqual((full3["expected_outputs"], full3["expected_pairwise_judgments"], full3["expected_base_metric_judgments"]), (120, 360, 240))
        self.assertEqual((full2["expected_traces"], full2["expected_trace_audits"]), (30, 30))
        self.assertEqual(full2["max_adjudications_per_output"], 1)

    def test_valid_manifests_and_negative_schemas(self):
        for phase in ("pilot", "final"):
            with self.subTest(phase=phase):
                self.assertEqual(ev.validate_manifest(manifest(phase)), [])
        record = manifest()
        del record["models"]
        self.assertTrue(any("models" in error for error in ev.validate_record(record)))
        record = manifest()
        record["unexpected"] = True
        self.assertTrue(any("additional property" in error for error in ev.validate_record(record)))
        record = manifest()
        record["rubric"]["sha256"] = "Z" * 64
        self.assertTrue(ev.validate_record(record))
        record = manifest()
        record["generation_policy"]["network_mode_default"] = "disabled"
        self.assertTrue(ev.validate_record(record))

    def test_manipulated_rival_counter_cannot_derive_four_or_sixty(self):
        for phase in ("pilot", "final"):
            with self.subTest(phase=phase):
                record = manifest(phase)
                record["expected_counts"]["included_rivals"] = 1
                record["expected_counts"]["included_participants"] = 2
                record["expected_counts"]["expected_outputs"] = 4 if phase == "pilot" else 60
                derived = ev.compute_expected_counts(record)
                self.assertEqual(derived["included_rivals"], 2)
                self.assertEqual(derived["expected_outputs"], 6 if phase == "pilot" else 90)
                errors = ev.validate_manifest(record)
                self.assertTrue(any("included_rivals" in error for error in errors))
                self.assertTrue(any("expected_outputs" in error for error in errors))

    def test_every_expected_rival_needs_inclusion_or_exclusion_report(self):
        for rival in ev.EXPECTED_RIVAL_IDS:
            with self.subTest(rival=rival):
                record = manifest(rivals=3)
                record["included_rivals"].remove(rival)
                record["participants"] = [item for item in record["participants"] if item["participant_id"] != rival]
                record["excluded_participants"] = [item for item in record["excluded_participants"] if item["participant_id"] != rival]
                record["expected_counts"] = ev.calculate_expected_counts(record["expected_counts"]["briefs"], record["expected_counts"]["runs_per_brief"], 2)
                self.assertTrue(any(rival in error for error in ev.validate_manifest(record)))

    def test_count_drift_and_no_rival_fail(self):
        record = manifest()
        record["expected_counts"]["expected_outputs"] = 90
        self.assertTrue(any("expected_outputs" in error for error in ev.validate_manifest(record)))
        record = manifest()
        record["participants"] = record["participants"][:1]
        record["included_rivals"] = []
        record["expected_counts"] = ev.calculate_expected_counts(["B1", "B9"], 1, 0)
        self.assertTrue(any("rival" in error for error in ev.validate_manifest(record)))

    def test_offline_designation_bounds_and_brief(self):
        for run in (0, 2):
            record = manifest()
            record["generation_policy"]["offline_designation"]["run_index"] = run
            self.assertTrue(ev.validate_record(record))
        record = manifest("final")
        record["generation_policy"]["offline_designation"]["run_index"] = 4
        self.assertTrue(ev.validate_record(record))
        record = manifest()
        record["generation_policy"]["offline_designation"]["brief_id"] = "B2"
        self.assertTrue(ev.validate_manifest(record))

    def test_positive_record_kinds_and_empty_corrections(self):
        m = manifest()
        gen = generation(m, "helix-design", "B1")
        tr = trace(m, gen)
        au = audit(m, gen, A)
        metric = judgment(m, "j-valid")
        pair = pair_judgment(m, "p-valid", "P1", "J1", "AB", "O1", "O2")
        empty_corrections = {"schema_version": "1.0", "kind": "correction_manifest", "phase_id": m["phase_id"], "corrections": []}
        empty_matrix = {"schema_version": "1.0", "kind": "correction_matrix", "phase_id": "fixture-final",
                        "pilot_phase_id": m["phase_id"], "entries": []}
        state = {"schema_version": "1.0", "kind": "phase_state", "phase": "pilot", "phase_id": m["phase_id"],
                 "key_seal": {"sealed": False, "key_sha256": None, "sealed_at": None, "unblinded_at": None, "unblinding_receipt_sha256": None,
                              "key_location": "external_to_blind_packet"},
                 "evidence_freeze": {"frozen": False, "freeze_index_path": None, "freeze_index_sha256": None, "frozen_at": None}}
        dependency = ev._not_applicable_dependency()
        for record in (m, gen, tr, au, metric, pair, empty_corrections, empty_matrix, state, dependency):
            with self.subTest(kind=record["kind"] if "kind" in record else "dependency"):
                self.assertEqual(ev.validate_record(record), [])

    def test_cli_validate_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "record.json"
            ev.write_json(path, manifest())
            self.assertEqual(ev.main(["validate-record", "--schema", str(ev.SCHEMA_PATH), "--input", str(path)]), 0)
            record = manifest()
            del record["phase_id"]
            ev.write_json(path, record)
            self.assertEqual(ev.main(["validate-record", "--schema", str(ev.SCHEMA_PATH), "--input", str(path)]), 1)


class GateStructuralTests(unittest.TestCase):
    def setUp(self):
        self.ids = ["frontend-design", "impeccable"]
        self.verdicts = [{"rival_id": rival, "verdict": "win"} for rival in self.ids]

    def check_status(self, verdicts, phase_id="final-1"):
        result = {"phase": "final", "phase_id": phase_id, "rival_verdicts": verdicts}
        return ev.evaluate_gate(result, expected_rival_ids=self.ids, expected_phase_id="final-1")

    def test_empty_unknown_missing_duplicate_and_phase_are_not_pass(self):
        cases = {
            "empty": [],
            "unknown": [{"rival_id": "not-included", "verdict": "win"}],
            "missing": [self.verdicts[0]],
            "duplicate": [self.verdicts[0], dict(self.verdicts[0])],
        }
        for name, verdicts in cases.items():
            with self.subTest(case=name):
                gate = self.check_status(copy.deepcopy(verdicts))
                self.assertNotEqual(gate["status"], "pass")
                self.assertIn("invalid_scoring_state", gate["blockers"])
        gate = self.check_status(self.verdicts, phase_id="other-final")
        self.assertNotEqual(gate["status"], "pass")
        self.assertIn("invalid_scoring_state", gate["blockers"])

    def test_all_and_only_included_wins_or_draws_pass(self):
        self.assertEqual(self.check_status(self.verdicts)["status"], "pass")
        verdicts = [{"rival_id": rival, "verdict": "draw"} for rival in self.ids]
        self.assertEqual(self.check_status(verdicts)["status"], "pass")

    def test_missing_expected_gate_context_fails_closed(self):
        result = {"phase": "final", "phase_id": "final-1", "rival_verdicts": []}
        self.assertNotEqual(ev.evaluate_gate(result)["status"], "pass")


class JudgmentTests(unittest.TestCase):
    def setUp(self):
        self.m = manifest()
        j1_scores = scores(percent=90, tells=2, craft=4)
        self.j1 = judgment(self.m, "metric-j1", values=j1_scores)
        self.j2 = judgment(self.m, "metric-j2", slot="J2", values=scores(percent=100, tells=2, craft=4))

    def test_fidelity_exactly_ten_does_not_trigger(self):
        triggers = ev.disagreement_triggers(self.j1, self.j2)
        self.assertNotIn("fidelity_percent_diff_gt_10", triggers)
        with self.assertRaises(ev.EvaluationError):
            ev.aggregate_metrics(self.j1, self.j2)
        adj = judgment(self.m, "metric-adj-exact-ten", slot="ADJ", values=scores(percent=95))
        adj["adjudication_triggers"] = triggers
        combined = ev.aggregate_metrics(self.j1, self.j2, adj)
        self.assertEqual(combined["scores"]["fidelity"]["percent"], 95)

    def test_fidelity_over_ten_requires_one_exact_adj(self):
        self.j1["metric"]["scores"] = scores(percent=80, tells=2, craft=4)
        triggers = ev.disagreement_triggers(self.j1, self.j2)
        self.assertEqual(triggers, ["fidelity_items_or_pin_drift_diff", "fidelity_percent_diff_gt_10"])
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.aggregate_metrics(self.j1, self.j2)
        self.assertEqual(caught.exception.code, "adjudication_multiplicity_invalid")
        adj = judgment(self.m, "metric-adj", slot="ADJ", values=scores(percent=97, tells=3, craft=5))
        adj["adjudication_triggers"] = triggers
        combined = ev.aggregate_metrics(self.j1, self.j2, adj)
        self.assertEqual(combined["source"], "ADJ")
        self.assertEqual(combined["scores"]["fidelity"]["percent"], 97)
        self.assertEqual(combined["scores"]["tells"]["count"], 3)
        adj["adjudication_triggers"] = ["tells_diff"]
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.aggregate_metrics(self.j1, self.j2, adj)
        self.assertEqual(caught.exception.code, "adjudication_trigger_invalid")

    def test_no_trigger_forbids_adj_and_base_scalars_average(self):
        self.j1["metric"]["scores"] = copy.deepcopy(self.j2["metric"]["scores"])
        adj = judgment(self.m, "unexpected-adj", slot="ADJ")
        adj["adjudication_triggers"] = ["craft_mean_diff"]
        with self.assertRaises(ev.EvaluationError):
            ev.aggregate_metrics(self.j1, self.j2, adj)
        self.j1["metric"]["scores"]["tells"]["count"] = 1
        self.j2["metric"]["scores"]["tells"]["count"] = 2
        self.j1["metric"]["scores"]["floor"]["violations"] = 0
        self.j2["metric"]["scores"]["floor"]["violations"] = 1
        combined = ev.aggregate_metrics(self.j1, self.j2)
        self.assertEqual(combined["scores"]["tells"]["count"], 1.5)
        self.assertEqual(combined["scores"]["floor"]["violations"], 0.5)

    def test_all_disagreement_categories(self):
        cases = []
        left, right = copy.deepcopy(self.j1), copy.deepcopy(self.j2)
        left["metric"]["scores"] = scores(craft=1, percent=90)
        right["metric"]["scores"] = scores(craft=5, percent=100)
        cases.append(("craft_mean_diff", left, right))
        left, right = copy.deepcopy(self.j1), copy.deepcopy(self.j2)
        left["metric"]["scores"] = scores(tells=0, percent=90)
        right["metric"]["scores"] = scores(tells=3, percent=100)
        cases.append(("tells_diff", left, right))
        left, right = copy.deepcopy(self.j1), copy.deepcopy(self.j2)
        right["metric"]["scores"]["floor"]["failed_items"] = ["target"]
        cases.append(("floor_items_diff", left, right))
        for trigger, mutate in (("fidelity_items_or_pin_drift_diff", "constraints"),
                                ("fidelity_items_or_pin_drift_diff", "counts"),
                                ("fidelity_items_or_pin_drift_diff", "pin")):
            left, right = copy.deepcopy(self.j1), copy.deepcopy(self.j2)
            fidelity = right["metric"]["scores"]["fidelity"]
            if mutate == "constraints":
                fidelity["constraints"][0]["met"] = not fidelity["constraints"][0]["met"]
            elif mutate == "counts":
                fidelity["constraints_total"] += 1
            else:
                fidelity["pin_drift"] = True
            cases.append((trigger, left, right))
        left, right = copy.deepcopy(self.j1), copy.deepcopy(self.j2)
        right["metric"]["scores"]["diversity_axes"]["base"] = "different"
        cases.append(("diversity_axes_diff", left, right))
        for expected, left, right in cases:
            with self.subTest(trigger=expected):
                self.assertIn(expected, ev.disagreement_triggers(left, right))

    def test_duplicate_base_slot_is_rejected(self):
        duplicate = judgment(self.m, "another-j1", slot="J1")
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.aggregate_metrics(self.j1, duplicate)
        self.assertEqual(caught.exception.code, "missing_metric_judgment")

    def _pair(self, second_decision="second", slot2_decision=None):
        records = []
        for slot in ("J1", "J2"):
            second = second_decision if slot == "J1" or slot2_decision is None else slot2_decision
            records.extend([
                pair_judgment(self.m, f"{slot}-ab", "P1", slot, "AB", "H", "R", "first"),
                pair_judgment(self.m, f"{slot}-ba", "P1", slot, "BA", "R", "H", second),
            ])
        return records

    def test_swapped_order_win_disagreement_and_ties(self):
        self.assertEqual(ev.compare_pair_orders("H", "R", self._pair()), "helix")
        # Both orders favor different labels, therefore each slot ties.
        self.assertEqual(ev.compare_pair_orders("H", "R", self._pair(second_decision="first")), "tie")
        # Judge slots favor different participants, therefore the pair ties.
        self.assertEqual(ev.compare_pair_orders("H", "R", self._pair(slot2_decision="first")), "tie")
        tied = self._pair()
        for record in tied:
            record["pairwise"]["decision"] = "tie"
        self.assertEqual(ev.compare_pair_orders("H", "R", tied), "tie")

    def test_wrong_order_labels_and_changed_retry_packet_are_blocked(self):
        records = self._pair()
        records[0]["pairwise"]["first_label"], records[0]["pairwise"]["second_label"] = records[0]["pairwise"]["second_label"], records[0]["pairwise"]["first_label"]
        with self.assertRaises(ev.EvaluationError):
            ev.compare_pair_orders("H", "R", records)
        records = self._pair()
        invalid = pair_judgment(self.m, "old-invalid-packet", "P1", "J1", "AB", "H", "R", "invalid", "invalid")
        invalid["packet_sha256"] = "0" * 64
        records.append(invalid)
        with self.assertRaises(ev.EvaluationError):
            ev.compare_pair_orders("H", "R", records)

    def test_invalid_pair_order_is_never_imputed_tie(self):
        records = self._pair()
        del records[1]
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.compare_pair_orders("H", "R", records)
        self.assertEqual(caught.exception.code, "missing_pairwise_judgment")
        records = self._pair()
        records[0]["status"] = "invalid"
        records[0]["invalid_reason"] = "judge_error"
        with self.assertRaises(ev.EvaluationError):
            ev.compare_pair_orders("H", "R", records)

    def test_one_retained_invalid_retry_is_allowed(self):
        records = self._pair()
        invalid = pair_judgment(self.m, "old-invalid", "P1", "J1", "AB", "H", "R", "invalid", "invalid")
        records.append(invalid)
        self.assertEqual(ev.compare_pair_orders("H", "R", records), "helix")
        records.append(pair_judgment(self.m, "extra-invalid", "P1", "J1", "AB", "H", "R", "invalid", "invalid"))
        with self.assertRaises(ev.EvaluationError):
            ev.compare_pair_orders("H", "R", records)


class FidelityCoherenceTests(unittest.TestCase):
    def test_equivalent_integer_and_float_100_are_valid(self):
        record = judgment(manifest(), "valid-float-100", values=scores(percent=100))
        record["metric"]["scores"]["fidelity"]["percent"] = 100.0
        self.assertEqual(ev.validate_record(record), [])
        self.assertEqual(ev.fidelity_errors(record), [])

    def test_impossible_100_with_unmet_requirements_is_schema_and_aggregate_invalid(self):
        m = manifest()
        bad = judgment(m, "impossible-100", values=scores(percent=100))
        for field in ("constraints", "must_show"):
            for item in bad["metric"]["scores"]["fidelity"][field]:
                item["met"] = False
        good = judgment(m, "good-j2", slot="J2", values=scores(percent=100))
        self.assertTrue(ev.validate_record(bad))
        self.assertTrue(ev.fidelity_errors(bad))
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.aggregate_metrics(bad, good)
        self.assertEqual(caught.exception.code, "invalid_judgment")
        records = {kind: [] for kind in ev.RECORD_DIRS}
        records["judgment"] = [(Path("impossible.json"), bad)]
        with self.assertRaises(ev.EvaluationError):
            ev._strict_schema_records(records, m)

    def test_percent_count_and_pin_inconsistencies_are_rejected(self):
        m = manifest()
        for mutator in (
            lambda value: value["fidelity"].update(percent=50),
            lambda value: value["fidelity"].update(constraints_met=value["fidelity"]["constraints_met"] + 1),
            lambda value: value["fidelity"].update(pin_drift=True),
        ):
            with self.subTest(mutator=mutator):
                bad = judgment(m, "bad-fidelity", values=scores(percent=100))
                mutator(bad["metric"]["scores"])
                self.assertTrue(ev.fidelity_errors(bad))
                good = judgment(m, "good-fidelity", slot="J2")
                with self.assertRaises(ev.EvaluationError):
                    ev.aggregate_metrics(bad, good)

    def test_impossible_pinned_100_cannot_win(self):
        candidate = {"mean_tells": 0.0, "mean_floor": 0.0, "mean_fidelity": 100.0,
                     "mean_craft": 5.0, "hit_count": 0, "mean_matching_axes": -1.0}
        rival = {"mean_tells": 2.0, "mean_floor": 0.0, "mean_fidelity": 100.0,
                 "mean_craft": 4.0, "hit_count": 0, "mean_matching_axes": 1.0}
        impossible = scores(percent=100)
        for field in ("constraints", "must_show"):
            for item in impossible["fidelity"][field]:
                item["met"] = False
        stats = {"helix_brief_wins": 10, "helix_pair_wins": 20, "rival_brief_wins": 0,
                 "rival_pair_wins": 0, "ties": 10, "invalid": 0, "briefs_with_valid_pairs": 10}
        pinned = {"B9": [copy.deepcopy(impossible)] * 3, "B10": [scores(percent=100)] * 3}
        result = ev.score_rival(candidate, rival, stats, pinned)
        self.assertEqual(result["verdict"], "loss")
        self.assertIn("pinned_failure", result["blockers"])


class VerdictAndDiversityTests(unittest.TestCase):
    def summary(self, **updates):
        result = {"mean_tells": 0.0, "mean_floor": 0.0, "mean_fidelity": 100.0,
                  "mean_craft": 4.0, "hit_count": 0, "mean_matching_axes": 0.0}
        result.update(updates)
        return result

    def pairs(self, wins=10):
        return {"helix_pair_wins": wins * 2, "rival_pair_wins": 0, "ties": 30 - wins * 2,
                "invalid": 0, "helix_brief_wins": wins, "rival_brief_wins": 0, "briefs_with_valid_pairs": 10}

    def pinned(self, pin=False):
        return {"B9": [scores(pin_drift=pin)] * 3, "B10": [scores(pin_drift=pin)] * 3}

    def test_five_four_three_condition_verdicts(self):
        candidate = self.summary(mean_matching_axes=-1.0)
        rival = self.summary(mean_tells=2.0, mean_floor=1.0, mean_craft=4.0, mean_matching_axes=1.0)
        self.assertEqual(ev.score_rival(candidate, rival, self.pairs(), self.pinned())["verdict"], "win")
        # Exactly four conditions hold: candidate loses only tells.
        candidate = self.summary(mean_tells=2.0, mean_floor=1.0, mean_matching_axes=-1.0)
        result = ev.score_rival(candidate, rival, self.pairs(), self.pinned())
        self.assertEqual(result["verdict"], "draw")
        self.assertEqual(sum(result["conditions"].values()), 4)
        # Now floor and fidelity fail as well: at most three hold => loss.
        candidate = self.summary(mean_tells=3.0, mean_floor=2.0, mean_fidelity=90.0, mean_matching_axes=-1.0)
        self.assertEqual(ev.score_rival(candidate, rival, self.pairs(), self.pinned())["verdict"], "loss")

    def test_six_brief_threshold_and_two_of_three_pins(self):
        candidate = self.summary(mean_matching_axes=-1.0)
        rival = self.summary(mean_tells=2.0, mean_matching_axes=1.0)
        short = self.pairs(wins=5)
        short.update({"helix_pair_wins": 10, "ties": 20, "briefs_with_valid_pairs": 10})
        self.assertFalse(ev.score_rival(candidate, rival, short, self.pinned())["conditions"]["craft_pair_wins"])
        runs = self.pinned()
        runs["B9"] = [scores(percent=100), scores(percent=100), scores(percent=90)]
        self.assertTrue(ev.score_rival(candidate, rival, self.pairs(), runs)["conditions"]["fidelity"])
        runs["B9"] = [scores(percent=100), scores(percent=90), scores(percent=90)]
        self.assertFalse(ev.score_rival(candidate, rival, self.pairs(), runs)["conditions"]["fidelity"])

    def test_pin_drift_is_blocker_and_loss_even_with_other_conditions(self):
        candidate = self.summary(mean_matching_axes=-1.0)
        rival = self.summary(mean_tells=2.0, mean_matching_axes=1.0)
        result = ev.score_rival(candidate, rival, self.pairs(), self.pinned(pin=True))
        self.assertEqual(result["verdict"], "loss")
        self.assertTrue(result["pinned_failure"])
        self.assertIn("pinned_failure", result["blockers"])

    def test_cross_brief_diversity_forced_axes_and_group_hit(self):
        observations = [
            {"generation_id": "g1", "brief_id": "B1", "scores": scores(unique="same")},
            {"generation_id": "g2", "brief_id": "B1", "scores": scores(unique="same")},
            {"generation_id": "g3", "brief_id": "B2", "scores": scores(unique="different")},
        ]
        result = ev.diversity_metrics(observations)
        self.assertEqual(result["cross_brief_pairs"], 2)
        self.assertEqual(result["hit_count"], 0)
        observations[1]["brief_id"] = "B2"
        observations[1]["scores"]["diversity_axes"]["type"] = "different"
        self.assertEqual(ev.diversity_metrics(observations)["hit_count"], 1)
        forced = copy.deepcopy(observations)
        for item in forced[:2]:
            item["scores"]["diversity_axes"]["brief_forced_axes"] = list(ev.AXES)
        self.assertEqual(ev.diversity_metrics(forced)["hit_count"], 0)
        group = []
        for index, brief in enumerate(("B1", "B2", "B3")):
            value = scores(unique="same")
            value["diversity_axes"]["base"] = f"base-{brief}"
            value["diversity_axes"]["type"] = f"type-{brief}"
            value["diversity_axes"]["layout"] = f"layout-{brief}"
            group.append({"generation_id": f"group-{index}", "brief_id": brief, "scores": value})
        self.assertEqual(ev.diversity_metrics(group)["hit_count"], 1)

    def test_circular_hue_threshold_wraparound_and_expected_hit_count(self):
        left = {"generation_id": "hue-left", "brief_id": "B1", "scores": scores(unique="same")}
        right = {"generation_id": "hue-right", "brief_id": "B2", "scores": scores(unique="same")}
        # Four matching axes, two non-matching axes: expected mean=4 and HIT=1.
        right["scores"]["diversity_axes"]["material"] = "different-material"
        right["scores"]["diversity_axes"]["first_viewport"] = "different-viewport"
        for low, high in ((0, 29), (350, 10), (0, 30)):
            with self.subTest(low=low, high=high):
                left["scores"]["diversity_axes"]["color_logic"] = str(low)
                right["scores"]["diversity_axes"]["color_logic"] = str(high)
                result = ev.diversity_metrics([left, right])
                self.assertEqual(result["mean_matching_axes"], 4)
                self.assertEqual(result["hit_count"], 1)
        left["scores"]["diversity_axes"]["color_logic"] = "0"
        right["scores"]["diversity_axes"]["color_logic"] = "31"
        result = ev.diversity_metrics([left, right])
        self.assertEqual(result["mean_matching_axes"], 3)
        self.assertEqual(result["hit_count"], 0)
        # With four other axes non-matching, base+color gives only 2, never an invented HIT.
        for axis in ("type", "layout", "material", "first_viewport"):
            right["scores"]["diversity_axes"][axis] = f"different-{axis}"
        right["scores"]["diversity_axes"]["color_logic"] = "29"
        result = ev.diversity_metrics([left, right])
        self.assertEqual(result["mean_matching_axes"], 2)
        self.assertEqual(result["hit_count"], 0)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "phase"
        self.key = Path(self.temporary.name) / "custodian-key.json"
        self.m = manifest()
        self.generations = {}

    def tearDown(self):
        self.temporary.cleanup()

    def _write_capture(self, gen):
        capture_id = f"capture-{gen['generation_id']}"
        directory = self.root / "captures" / capture_id
        directory.mkdir(parents=True, exist_ok=True)
        image_records = []
        for spec in ev.required_states_for_brief(gen["brief_id"]):
            path = directory / f"{spec['image_id']}.png"
            path.write_bytes(PNG)
            image_records.append({
                "image_id": spec["image_id"], "state": spec["state"],
                "viewport": {"width": spec["width"], "height": spec["height"]},
                "full_page": spec["full_page"], "path": path.relative_to(self.root).as_posix(),
                "sha256": ev.sha256_file(path), "bytes": path.stat().st_size,
                "status": "captured", "error": None,
            })
        floor_items = [{"item_id": name, "status": "pass", "evidence": "unit fixture"}
                       for name in ("lang", "landmarks", "image_alt", "contrast", "target_size", "focus", "reduced_motion")]
        report = {"floor_items": floor_items, "console_errors": 0, "external_requests": [],
                  "reduced_motion_status": "pass", "unavailable_checks": []}
        report_path = directory / "neutral-report.json"
        ev.write_json(report_path, report)
        record = {
            "schema_version": "1.0", "kind": "capture", "capture_id": capture_id,
            "phase": self.m["phase"], "phase_id": self.m["phase_id"], "brief_id": gen["brief_id"],
            "generation_id": gen["generation_id"], "captured_at": NOW,
            "capture_command": "unit fixture helper",
            "runtime": {"name": "unit-fixture", "version": None, "available": True, "unavailable_reason": None},
            "images": image_records,
            "sanitization": {"source_sha256": gen["output"]["sha256"], "sanitized_sha256": gen["output"]["sha256"],
                             "stripped": [], "residual_scan": "pass", "residual_matches": [], "method_version": "fixture"},
            "neutral_checks": report | {"path": report_path.relative_to(self.root).as_posix(),
                                        "sha256": ev.sha256_file(report_path)},
            "status": "complete", "limitations": ["unit fixture"], "producer": {"kind": "implementation_helper", "name": "fixture"},
        }
        self.assertEqual(ev.validate_record(record), [])
        ev.write_json(self.root / "captures" / f"{capture_id}.json", record)
        return record

    def build(self, stop="audited", include_traces=True, generation_mutator=None, judgment_mutator=None):
        self.root.mkdir(parents=True, exist_ok=True)
        for directory in ev.RECORD_DIRS.values():
            (self.root / directory).mkdir(exist_ok=True)
        ev.write_json(self.root / "phase_manifest.json", self.m)
        state = {"schema_version": "1.0", "kind": "phase_state", "phase": self.m["phase"], "phase_id": self.m["phase_id"],
                 "key_seal": {"sealed": False, "key_sha256": None, "sealed_at": None, "unblinded_at": None, "unblinding_receipt_sha256": None,
                              "key_location": "external_to_blind_packet"},
                 "evidence_freeze": {"frozen": False, "freeze_index_path": None, "freeze_index_sha256": None, "frozen_at": None}}
        ev.write_json(self.root / "phase_state.json", state)
        ev.write_json(self.root / "run_status.json", ev.initial_run_status(self.m))
        traces = {}
        for participant in self.m["participants"]:
            if participant["availability"] != "included":
                continue
            for brief in self.m["expected_counts"]["briefs"]:
                for run in range(1, self.m["expected_counts"]["runs_per_brief"] + 1):
                    gen = generation(self.m, participant["participant_id"], brief, run=run)
                    if gen["execution"]["network"]["mode"] == "disabled":
                        probes = write_structured_probes(self.root, self.m, gen)
                        gen["execution"]["network"]["probe"] = probes["probe"]
                        gen["execution"]["network"]["control_plane_probe"] = probes["control_plane_probe"]
                    if generation_mutator:
                        generation_mutator(gen)
                    self.generations[gen["generation_id"]] = gen
                    self._write_capture(gen)
                    if participant["participant_id"] == "helix-design" and include_traces:
                        tr = trace(self.m, gen)
                        trace_path = self.root / "traces" / f"trace-{gen['generation_id']}.json"
                        ev.write_json(trace_path, tr)
                        gen["reference_trace"].update({"path": trace_path.relative_to(self.root).as_posix(),
                                                       "sha256": ev.sha256_file(trace_path), "status": "valid"})
                    elif participant["participant_id"] == "helix-design":
                        gen["reference_trace"]["status"] = "missing"
                    ev.write_json(self.root / "generations" / f"{gen['generation_id']}.json", gen)
        ev.seal_labels_and_pairs(self.root, "unit-test-seed", self.key)
        if stop == "sealed":
            return
        blind = ev.read_json(self.root / "blind_manifest.json")
        participant_by_label = {}
        if self.m["phase"] == "final":
            # Synthetic fixture assembly only: no judge executes or reads this key.
            # Role-conditioned values exercise a structurally passable full gate.
            key_labels = ev.read_json(self.key)["labels"]
            participant_by_label = {key_labels[generation_id]: gen["participant_id"]
                                    for generation_id, gen in self.generations.items()}
        serial = 0
        for brief_id, labels in blind["labels"].items():
            for label in labels:
                values = scores(unique=label)
                if self.m["phase"] == "final" and participant_by_label[label] != "helix-design":
                    values = scores(tells=2, floor=1, craft=4, unique="synthetic-rival-convergence")
                elif self.m["phase"] == "final":
                    values = scores(tells=0, floor=0, craft=5, unique=label)
                for slot in ("J1", "J2"):
                    serial += 1
                    record = judgment(self.m, f"metric-{serial}", label=label, slot=slot, values=values)
                    record["packet_sha256"] = blind["packets"][label]["packet_sha256"]
                    record["brief_id"] = brief_id
                    if judgment_mutator:
                        judgment_mutator(record)
                    ev.write_json(self.root / "judgments" / f"{record['judgment_id']}.json", record)
        for pair in blind["pairs"]:
            for slot in ("J1", "J2"):
                for order in ("AB", "BA"):
                    serial += 1
                    first, second = ((pair["helix_label"], pair["rival_label"]) if order == "AB"
                                     else (pair["rival_label"], pair["helix_label"]))
                    decision = "first" if order == "AB" else "second"
                    record = pair_judgment(self.m, f"pair-{serial}", pair["pair_id"], slot, order, first, second, decision)
                    record["packet_sha256"] = blind["pair_packets"][f"{pair['pair_id']}/{order}"]
                    record["brief_id"] = pair["brief_id"]
                    if judgment_mutator:
                        judgment_mutator(record)
                    ev.write_json(self.root / "judgments" / f"{record['judgment_id']}.json", record)
        ev.freeze_evidence(self.root)
        if stop == "frozen":
            return
        ev.unblind(self.root, self.key)
        if stop == "unblinded":
            return
        frozen = ev.read_json(self.root / "freeze_index.json")
        by_generation = {entry["record_id"]: entry for entry in frozen["entries"] if entry["record_kind"] == "transfer_trace"}
        for generation_id, entry in by_generation.items():
            gen = next(gen for gen in self.generations.values() if gen["generation_id"] == entry["record_id"].removeprefix("trace-"))
            record = audit(self.m, gen, entry["sha256"])
            ev.write_json(self.root / "audits" / f"{record['audit_id']}.json", record)

    def test_complete_pilot_lifecycle_and_pilot_gate(self):
        self.build()
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertEqual(report["status"], "pass", report["blockers"])
        self.assertEqual(report["actual"]["outputs_completed"], 6)
        self.assertEqual(report["actual"]["base_metric_judgments_valid"], 12)
        self.assertEqual(report["actual"]["pairwise_judgments_valid"], 16)
        self.assertEqual(report["actual"]["offline_runs_passed"], 1)
        result = ev.score_phase(self.root)
        self.assertEqual(result["diagnostic_verdict"], "diagnostic_no_findings")
        self.assertEqual(result["rival_verdicts"], [])
        self.assertEqual(result["gate"]["status"], "not_applicable_pilot")
        self.assertEqual(ev.gate_phase(self.root, "pilot")["status"], "not_applicable_pilot")
        self.assertGreater(len(result["pilot_pair_stats"]), 0)

    def test_synthetic_full_validate_score_gate_is_structurally_passable(self):
        """Exercise helpers only; these 90 outputs are not real model/probe evidence."""
        self.m = manifest("final")
        self.build()
        temporary = Path(self.temporary.name)
        tasks = temporary / "TASKS.md"
        corrections = temporary / "corrections.json"
        matrix = temporary / "correction_matrix.json"
        tasks.write_text("- [ ] T501: Synthetic pilot | depends: T350\n- [ ] T502: Synthetic final | depends: T501\n")
        ev.write_json(corrections, {"schema_version": "1.0", "kind": "correction_manifest",
                                    "phase_id": "fixture-pilot", "corrections": []})
        ev.write_json(matrix, {"schema_version": "1.0", "kind": "correction_matrix",
                               "phase_id": self.m["phase_id"], "pilot_phase_id": "fixture-pilot", "entries": []})
        report = ev.validate_phase_report(self.root, "final", tasks, corrections, matrix)
        self.assertEqual(report["status"], "pass", report["blockers"])
        self.assertEqual(report["actual"]["outputs_completed"], 90)
        self.assertEqual(report["actual"]["base_metric_judgments_valid"], 180)
        self.assertEqual(report["actual"]["pairwise_judgments_valid"], 240)
        self.assertEqual(report["actual"]["traces_valid"], 30)
        self.assertEqual(report["actual"]["audits_passed"], 30)
        self.assertEqual(report["actual"]["offline_runs_passed"], 1)
        result = ev.score_phase(self.root)
        self.assertEqual(ev.validate_record(result, kind="phase_result"), [])
        self.assertEqual(result["counts"], {"outputs": 90, "participants": 3, "included_rivals": 2,
                                             "briefs": 10, "runs_per_brief": 3})
        self.assertEqual({item["verdict"] for item in result["rival_verdicts"]}, {"win"})
        public_fields = {"helix_pair_wins", "rival_pair_wins", "ties", "invalid", "helix_brief_wins",
                         "rival_brief_wins", "briefs_with_valid_pairs"}
        for verdict in result["rival_verdicts"]:
            self.assertIn("rival_id", verdict)
            self.assertEqual(set(verdict["pair_stats"]), public_fields)
            self.assertNotIn("pairs", verdict["pair_stats"])
            self.assertNotIn("pairs_total", verdict["pair_stats"])
            self.assertNotIn("briefs_evaluated", verdict["pair_stats"])
            self.assertNotIn("rival_id", verdict["pair_stats"])
        self.assertEqual(result["gate"]["status"], "pass", result["gate"])
        gate = ev.gate_phase(self.root, "final", tasks, corrections, matrix)
        self.assertEqual(gate["status"], "pass", gate)
        self.assertEqual(ev.read_json(self.root / "phase_result.json")["gate"], gate)

    def test_unblind_before_freeze_fails_closed(self):
        self.build(stop="sealed")
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.unblind(self.root, self.key)
        self.assertIn(caught.exception.code, {"evidence_not_frozen_before_unblinding", "freeze_hash_mismatch"})
        self.assertIsNone(ev.read_json(self.root / "phase_state.json")["key_seal"]["unblinded_at"])

    def test_participants_cannot_receive_different_briefs(self):
        other_brief = ev.frozen_brief_texts(self.m)["B9"]
        def mutate(gen):
            if gen["participant_id"] == "frontend-design" and gen["brief_id"] == "B1":
                gen["brief_text"] = other_brief
                gen["brief_text_sha256"] = ev.sha256_bytes(other_brief.encode("utf-8"))
        self.build(generation_mutator=mutate)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("generation_input_leakage", {item["code"] for item in report["blockers"]})

    def test_j1_j2_packet_hashes_must_match_canonical_blind_packet(self):
        def mutate(record):
            if record["judgment_id"] == "metric-2":
                record["packet_sha256"] = "0" * 64
        with self.assertRaises(ev.EvaluationError) as caught:
            self.build(stop="frozen", judgment_mutator=mutate)
        self.assertEqual(caught.exception.code, "invalid_judgment")
        self.assertIn("canonical blind packet", caught.exception.message)

    def test_generator_thread_cannot_be_reused_as_judge(self):
        def mutate(record):
            if record["judgment_id"] == "metric-1":
                reused = "thread-g-frontend-design-B1-1"
                record["judge_thread_id"] = reused
                record["producer"]["thread_id"] = reused
        with self.assertRaises(ev.EvaluationError) as caught:
            self.build(stop="frozen", judgment_mutator=mutate)
        self.assertEqual(caught.exception.code, "generation_context_not_fresh")

    def test_generator_thread_cannot_be_reused_as_auditor(self):
        self.build()
        path = sorted((self.root / "audits").glob("*.json"))[0]
        record = ev.read_json(path)
        reused = "thread-g-helix-design-B1-1"
        record["auditor_thread_id"] = reused
        record["producer"]["thread_id"] = reused
        ev.write_json(path, record)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("reference_trace_audit_failed", {item["code"] for item in report["blockers"]})

    def test_capture_after_seal_is_rejected(self):
        self.build(stop="sealed")
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.capture_phase(self.root)
        self.assertEqual(caught.exception.code, "invalid_scoring_state")

    def test_preexisting_audit_blocks_unblinding(self):
        self.build(stop="frozen")
        frozen = ev.read_json(self.root / "freeze_index.json")
        entry = next(item for item in frozen["entries"] if item["record_kind"] == "transfer_trace")
        gen = self.generations[entry["record_id"].removeprefix("trace-")]
        record = audit(self.m, gen, entry["sha256"])
        ev.write_json(self.root / "audits" / f"{record['audit_id']}.json", record)
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.unblind(self.root, self.key)
        self.assertEqual(caught.exception.code, "invalid_scoring_state")

    def test_audit_file_must_follow_real_unblinding_marker(self):
        self.build()
        path = sorted((self.root / "audits").glob("*.json"))[0]
        old = (self.root / "unblinded.json").stat().st_mtime_ns - 1_000_000
        os.utime(path, ns=(old, old))
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("invalid_scoring_state", {item["code"] for item in report["blockers"]})

    def test_renamed_retrodated_audit_uses_actual_path_and_is_rejected(self):
        self.build()
        canonical = self.root / "audits" / "audit-g-helix-design-B1-1.json"
        renamed = self.root / "audits" / "renamed-old-audit.json"
        canonical.rename(renamed)
        old = (self.root / "unblinded.json").stat().st_mtime_ns - 1_000_000
        os.utime(renamed, ns=(old, old))
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("invalid_scoring_state", {item["code"] for item in report["blockers"]})
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.record_trace_audit(ev.read_json(renamed), ev.read_json(self.root / "freeze_index.json"), self.root)
        self.assertEqual(caught.exception.code, "invalid_scoring_state")
        self.assertIn("canonically", caught.exception.message)

    def test_audit_trace_generation_and_brief_must_agree(self):
        self.build()
        path = self.root / "audits" / "audit-g-helix-design-B1-1.json"
        record = ev.read_json(path)
        record["generation_id"] = "g-helix-design-B9-1"
        record["brief_id"] = "B9"
        ev.write_json(path, record)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("reference_trace_audit_failed", {item["code"] for item in report["blockers"]})

    def test_unblinding_mapping_cannot_be_rewritten_after_publication(self):
        self.build()
        path = self.root / "unblinded.json"
        mapping = ev.read_json(path)
        first = next(iter(mapping["labels"]))
        mapping["labels"][first] = "O" + "f" * 20
        ev.write_json(path, mapping)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("freeze_hash_mismatch", {item["code"] for item in report["blockers"]})

    def test_mapping_fields_and_joint_retrodatation_require_anchored_receipt(self):
        self.build()
        mapping_path = self.root / "unblinded.json"
        receipt_path = self.root / "unblinding-receipt.json"
        state_path = self.root / "phase_state.json"
        original = tuple(ev.read_json(path) for path in (mapping_path, receipt_path, state_path))
        cases = (
            ("phase_id", "different-phase"),
            ("published_at", "2020-01-01T00:00:00Z"),
            ("key_sha256", "0" * 64),
            ("blind_manifest_sha256", "0" * 64),
        )
        for field, value in cases:
            with self.subTest(field=field):
                mapping, receipt, state = copy.deepcopy(original)
                mapping[field] = value
                if field == "published_at":
                    # This joint mutation previously bypassed the unbound mapping checks.
                    state["key_seal"]["unblinded_at"] = value
                    receipt["published_at"] = value
                ev.write_json(mapping_path, mapping)
                receipt["unblinded_sha256"] = ev.sha256_file(mapping_path)
                ev.write_json(receipt_path, receipt)
                if field != "published_at":
                    # Keep the new receipt anchored so the exact mapping checks,
                    # rather than an incidental receipt mismatch, reject these cases.
                    state["key_seal"]["unblinding_receipt_sha256"] = ev.sha256_file(receipt_path)
                ev.write_json(state_path, state)
                report = ev.validate_phase_report(self.root, "pilot")
                self.assertIn("freeze_hash_mismatch", {item["code"] for item in report["blockers"]})
                for path, record in zip((mapping_path, receipt_path, state_path), original):
                    ev.write_json(path, record)
        state = copy.deepcopy(original[2])
        state["key_seal"]["unblinding_receipt_sha256"] = "0" * 64
        ev.write_json(state_path, state)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("freeze_hash_mismatch", {item["code"] for item in report["blockers"]})

    def test_frozen_record_change_blocks_unblinding(self):
        self.build(stop="frozen")
        path = self.root / "generations" / f"{next(iter(self.generations))}.json"
        record = ev.read_json(path)
        record["limitations"].append("tampered")
        ev.write_json(path, record)
        self.assertTrue(ev.verify_frozen_hashes(self.root))
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.unblind(self.root, self.key)
        self.assertEqual(caught.exception.code, "freeze_hash_mismatch")

    def test_wrong_key_blocks_unblinding(self):
        self.build(stop="frozen")
        wrong = dict(ev.read_json(self.key))
        wrong["label_seed"] = "changed"
        ev.write_json(self.key, wrong)
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.unblind(self.root, self.key)
        self.assertEqual(caught.exception.code, "key_hash_mismatch")

    def test_missing_trace_prevents_freeze(self):
        with self.assertRaises(ev.EvaluationError) as caught:
            self.build(stop="frozen", include_traces=False)
        self.assertEqual(caught.exception.code, "missing_reference_trace")

    def test_missing_frozen_trace_hash_rejects_audit(self):
        self.build(stop="frozen")
        frozen = ev.read_json(self.root / "freeze_index.json")
        gen = self.generations["g-helix-design-B1-1"]
        record = audit(self.m, gen, "0" * 64)
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.record_trace_audit(record, frozen, self.root)
        self.assertIn(caught.exception.code, {"invalid_scoring_state", "freeze_hash_mismatch"})
        ev.unblind(self.root, self.key)
        with self.assertRaises(ev.EvaluationError) as caught:
            ev.record_trace_audit(record, frozen, self.root)
        self.assertEqual(caught.exception.code, "freeze_hash_mismatch")

    def test_reused_auditor_thread_is_blocked(self):
        self.build()
        paths = sorted((self.root / "audits").glob("*.json"))
        first = ev.read_json(paths[0])
        second_path = paths[1]
        second = ev.read_json(second_path)
        second["auditor_thread_id"] = first["auditor_thread_id"]
        second["producer"]["thread_id"] = first["auditor_thread_id"]
        ev.write_json(second_path, second)
        report = ev.validate_phase_report(self.root, "pilot")
        self.assertIn("reference_trace_audit_failed", {item["code"] for item in report["blockers"]})

    def test_residual_identifier_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "index.html").write_text("<!-- helix-design --><meta name='x' content='impeccable'><main>safe</main>")
            destination = root / "copy"
            source = root / "source"
            source.mkdir()
            (source / "index.html").write_text("<!-- helix-design --><meta name='x' content='impeccable'><main>safe</main>")
            result = ev.sanitize_output_copy(source, destination)
            self.assertIn("html_comments", result["stripped"])
            self.assertIn("meta_tags", result["stripped"])
            self.assertEqual(ev.scan_residual_identifiers(destination), [])
            (destination / "index.html").write_text("<script>const generation_id='g1'</script>")
            self.assertTrue(ev.scan_residual_identifiers(destination))


class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.corrections_path = self.root / "corrections.json"
        self.matrix_path = self.root / "correction_matrix.json"
        self.tasks_path = self.root / "TASKS.md"
        self.corrections = {"schema_version": "1.0", "kind": "correction_manifest", "phase_id": "pilot-1", "corrections": []}
        self.matrix = {"schema_version": "1.0", "kind": "correction_matrix", "phase_id": "final-1",
                       "pilot_phase_id": "pilot-1", "entries": []}
        self.tasks = "- [ ] T501: Pilot | depends: T350\n- [ ] T502: Full | depends: T501\n"

    def tearDown(self):
        self.temporary.cleanup()

    def write(self):
        ev.write_json(self.corrections_path, self.corrections)
        ev.write_json(self.matrix_path, self.matrix)
        self.tasks_path.write_text(self.tasks)

    def register(self):
        correction = {"correction_id": "PILOT-C01", "phase_id": "pilot-1", "source": "pilot_finding",
                      "rival_id": None, "evidence": ["finding.json"], "required_change": "fix fixture",
                      "task_id": "T510", "owner_files": ["owned.py"], "acceptance": ["unit test"],
                      "independent_qa": {"required": True, "status": "pending", "evidence": None},
                      "status": "open", "linked_result": None}
        entry = {"correction_id": "PILOT-C01", "task_id": "T510", "task_status": "completed",
                 "independent_qa_status": "passed", "qa_evidence": "qa/T510.json", "linked_result": "final/T510.json"}
        self.corrections["corrections"] = [correction]
        self.matrix["entries"] = [entry]
        self.tasks = ("- [ ] T501: Pilot | depends: T350\n"
                      "- [x] T510: Fix | depends: T501 | independent_qa: passed | qa_evidence: qa/T510.json\n"
                      "- [ ] T502: Full | depends: T501, T510\n")

    def test_empty_findings_requires_files_and_passes_empty_lists(self):
        self.write()
        result = ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path, final_phase_id="final-1")
        self.assertEqual(result["status"], "pass")
        for name in ("checked_task_ids", "checked_correction_ids", "unresolved", "blockers"):
            self.assertEqual(result[name], [])
        self.corrections_path.unlink()
        self.assertEqual(ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)["status"], "fail")

    def test_task_id_not_correction_id_drives_dag_check(self):
        self.register()
        self.write()
        self.assertEqual(ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path, final_phase_id="final-1")["status"], "pass")
        self.tasks = self.tasks.replace("depends: T501, T510", "depends: T501, PILOT-C01")
        self.write()
        result = ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)
        self.assertIn("correction_task_missing_in_dag", result["blockers"])
        self.assertIn("correction_id_in_dag", result["blockers"])

    def test_incomplete_task_missing_qa_and_matrix_mismatch_block(self):
        self.register()
        self.tasks = self.tasks.replace("- [x] T510", "- [ ] T510").replace("independent_qa: passed", "independent_qa: pending")
        self.write()
        result = ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)
        self.assertIn("correction_task_incomplete", result["blockers"])
        self.assertIn("correction_qa_missing", result["blockers"])
        self.assertEqual(result["unresolved"], ["PILOT-C01"])
        self.register()
        self.matrix["entries"][0]["task_id"] = "T511"
        self.write()
        self.assertIn("correction_matrix_mismatch", ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)["blockers"])

    def test_pilot_id_as_a_dag_task_heading_is_rejected(self):
        self.register()
        self.tasks += "- [x] PILOT-C02: Invalid task ID | depends: T501\n"
        self.write()
        result = ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)
        self.assertIn("correction_id_in_dag", result["blockers"])

    def test_empty_corrections_cannot_carry_matrix_entries(self):
        self.register()
        self.corrections["corrections"] = []
        self.write()
        result = ev.verify_dependency_check(self.tasks_path, self.corrections_path, self.matrix_path)
        self.assertEqual(result["status"], "fail")
        self.assertIn("correction_matrix_mismatch", result["blockers"])


class OfflineAndCaptureFailureTests(unittest.TestCase):
    def _bound_offline_record(self, root):
        m = manifest()
        gen = generation(m, "helix-design", "B1", mode="disabled")
        probes = write_structured_probes(root, m, gen)
        gen["execution"]["network"].update(probes)
        tr = trace(m, gen)
        au = audit(m, gen, A)
        return m, gen, tr, au

    def test_structured_probes_accept_only_bound_complete_fixture(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            m, gen, tr, au = self._bound_offline_record(root)
            blockers = []
            passed = ev._verify_offline([gen], [tr], [au], m, root, blockers)
            self.assertEqual(passed, 1, blockers)
            self.assertEqual(blockers, [])

    def test_strict_probe_schema_rejects_truthy_substitutions_and_unknown_fields(self):
        mutations = [
            ("empty environment", "probe", lambda r: r["environment"].update(environment_id="")),
            ("blank mechanism version", "probe", lambda r: r["environment"].update(mechanism_version="   ")),
            ("generic mechanism", "probe", lambda r: r["environment"].update(mechanism="sandbox")),
            ("boolean mechanism", "control_plane_probe", lambda r: r["environment"].update(mechanism=True)),
            ("empty probe id", "control_plane_probe", lambda r: r.update(probe_id="")),
            ("non-ISO timestamp", "probe", lambda r: r.update(observed_at="2026-12-31")),
            ("boolean timestamp", "control_plane_probe", lambda r: r.update(observed_at=True)),
            ("boolean egress evidence", "probe",
             lambda r: r["results"]["outbound_model_tool_egress"].update(evidence=True)),
            ("boolean web-search content", "probe",
             lambda r: r["results"]["web_search"].update(evidence={"type": "text", "content": True})),
            ("boolean control-plane evidence", "control_plane_probe",
             lambda r: r["results"]["tool_transport"].update(evidence=1)),
            ("integer attempted", "probe",
             lambda r: r["results"]["web_fetch"].update(attempted=1)),
            ("contradictory outcome", "probe",
             lambda r: r["results"]["web_fetch"].update(outcome="available")),
            ("unknown record field", "probe", lambda r: r.update(sandbox_verified=True)),
            ("unknown result field", "control_plane_probe",
             lambda r: r["results"]["thread_spawn_result"].update(available=True)),
            ("unknown result name", "probe", lambda r: r["results"].update(web="denied")),
        ]
        for name, field, mutate in mutations:
            with self.subTest(mutation=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                m, gen, tr, au = self._bound_offline_record(root)
                artifact = gen["execution"]["network"][field]
                path = root / artifact["path"]
                record = ev.read_json(path)
                self.assertEqual(ev.validate_record(record, kind=record["kind"]), [])
                mutate(record)
                if isinstance(record.get("environment"), dict):
                    record["environment_sha256"] = ev.sha256_json(record["environment"])
                if isinstance(record.get("run"), dict):
                    record["run_sha256"] = ev.sha256_json(record["run"])
                ev.write_json(path, record)
                self.assertTrue(ev.validate_record(record, kind=record["kind"]), name)
                gen["execution"]["network"][field] = ev._artifact(path, root)
                tr["network"]["probe"] = gen["execution"]["network"]["probe"]
                blockers = []
                passed = ev._verify_offline([gen], [tr], [au], m, root, blockers)
                self.assertEqual(passed, 0, name)
                self.assertIn("blocked_environment", {item["code"] for item in blockers}, name)

    def test_absent_egress_probe_remains_blocked_even_with_control_plane_proof(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            m, gen, tr, au = self._bound_offline_record(root)
            gen["execution"]["network"]["probe"] = None
            tr["network"]["probe"] = None
            blockers = []
            passed = ev._verify_offline([gen], [tr], [au], m, root, blockers)
            self.assertEqual(passed, 0)
            self.assertIn("blocked_environment", {item["code"] for item in blockers})

    def test_hash_valid_generic_probe_is_not_enforcement_evidence(self):
        m = manifest()
        gen = generation(m, "helix-design", "B1", mode="disabled")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for field in ("probe", "control_plane_probe"):
                path = root / f"{field}.json"
                ev.write_json(path, {"name": "plausible sandbox", "hash": A})
                gen["execution"]["network"][field] = ev._artifact(path, root)
            blockers = []
            passed = ev._verify_offline([gen], [trace(m, gen)], [audit(m, gen, A)], m, root, blockers)
        self.assertEqual(passed, 0)
        self.assertIn("blocked_environment", {item["code"] for item in blockers})

    def test_probe_run_binding_is_checked_beyond_file_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            m, gen, tr, au = self._bound_offline_record(root)
            artifact = gen["execution"]["network"]["probe"]
            path = root / artifact["path"]
            record = ev.read_json(path)
            record["run"]["prompt_sha256"] = "0" * 64
            record["run_sha256"] = ev.sha256_json(record["run"])
            ev.write_json(path, record)
            gen["execution"]["network"]["probe"] = ev._artifact(path, root)
            tr["network"]["probe"] = gen["execution"]["network"]["probe"]
            blockers = []
            ev._verify_offline([gen], [tr], [au], m, root, blockers)
        self.assertIn("blocked_environment", {item["code"] for item in blockers})
        self.assertTrue(any("binding" in item["message"] for item in blockers))

    def test_probe_environment_and_web_search_results_are_fail_closed(self):
        for field in ("control_plane_probe", "probe"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                m, gen, tr, au = self._bound_offline_record(root)
                artifact = gen["execution"]["network"][field]
                path = root / artifact["path"]
                record = ev.read_json(path)
                if field == "control_plane_probe":
                    record["environment"]["environment_id"] = "different-sandbox"
                    record["environment_sha256"] = ev.sha256_json(record["environment"])
                else:
                    record["results"]["web_search"] = "denied"
                ev.write_json(path, record)
                gen["execution"]["network"][field] = ev._artifact(path, root)
                tr["network"]["probe"] = gen["execution"]["network"]["probe"]
                blockers = []
                ev._verify_offline([gen], [tr], [au], m, root, blockers)
                self.assertIn("blocked_environment", {item["code"] for item in blockers})

    def test_non_designated_disabled_is_violation_even_with_probes(self):
        m = manifest()
        gen = generation(m, "frontend-design", "B1", mode="disabled")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for field in ("probe", "control_plane_probe"):
                path = root / f"{field}.json"
                ev.write_json(path, {"real": "fixture"})
                gen["execution"]["network"][field] = ev._artifact(path, root)
            blockers = []
            ev._verify_offline([gen], [], [], m, root, blockers)
        self.assertIn("network_disabled_violation", {item["code"] for item in blockers})
        self.assertNotIn("blocked_environment", {item["code"] for item in blockers})

    def test_missing_designated_sandbox_is_blocked_environment(self):
        m = manifest()
        gen = generation(m, "helix-design", "B1", mode="blocked_environment")
        gen["execution"]["runtime_status"] = "unavailable"
        gen["output"] = None
        self.assertEqual(ev.validate_record(gen), [])
        blockers = []
        with tempfile.TemporaryDirectory() as temporary:
            ev._verify_offline([gen], [], [], m, Path(temporary), blockers)
        self.assertIn("blocked_environment", {item["code"] for item in blockers})

    def test_prompt_is_not_offline_enforcement(self):
        m = manifest()
        gen = generation(m, "helix-design", "B1", mode="disabled")
        gen["execution"]["network"]["mechanism"] = "prompt instruction only"
        blockers = []
        with tempfile.TemporaryDirectory() as temporary:
            ev._verify_offline([gen], [], [], m, Path(temporary), blockers)
        self.assertIn("blocked_environment", {item["code"] for item in blockers})

    def test_additional_output_and_disabled_output_fail_counts_and_network(self):
        m = manifest()
        gens = [generation(m, participant["participant_id"], brief)
                for participant in m["participants"] if participant["availability"] == "included"
                for brief in m["expected_counts"]["briefs"]]
        extra = generation(m, "frontend-design", "B1", run=2, mode="disabled")
        gens.append(extra)
        blockers = []
        ev._verify_generation_semantics(gens, m, blockers)
        with tempfile.TemporaryDirectory() as temporary:
            ev._verify_offline(gens, [], [], m, Path(temporary), blockers)
        codes = {item["code"] for item in blockers}
        self.assertIn("missing_generation", codes)
        self.assertIn("network_disabled_violation", codes)

    @mock.patch.object(ev, "probe_browser_runtime", return_value={
        "name": "fixture-browser", "version": None, "available": False,
        "unavailable_reason": "intentional unit fixture absence",
    })
    def test_capture_records_real_unavailable_failure(self, _probe):
        m = manifest()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "phase"
            for directory in ev.RECORD_DIRS.values():
                (root / directory).mkdir(parents=True)
            output = Path(temporary) / "output"
            output.mkdir()
            (output / "index.html").write_text("<!doctype html><html lang='en'><main>Safe fixture</main></html>")
            gen = generation(m, "frontend-design", "B1")
            gen["output"]["dir"] = str(output)
            ev.write_json(root / "phase_manifest.json", m)
            ev.write_json(root / "generations" / f"{gen['generation_id']}.json", gen)
            ev.write_json(root / "run_status.json", ev.initial_run_status(m))
            state = {"schema_version": "1.0", "kind": "phase_state", "phase": "pilot", "phase_id": m["phase_id"],
                     "key_seal": {"sealed": False, "key_sha256": None, "sealed_at": None, "unblinded_at": None, "unblinding_receipt_sha256": None,
                                  "key_location": "external_to_blind_packet"},
                     "evidence_freeze": {"frozen": False, "freeze_index_path": None, "freeze_index_sha256": None, "frozen_at": None}}
            ev.write_json(root / "phase_state.json", state)
            records = ev.capture_phase(root)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "unavailable")
            self.assertTrue(all(image["status"] == "unavailable" and image["path"] is None for image in records[0]["images"]))
            self.assertTrue(records[0]["neutral_checks"]["unavailable_checks"])
            self.assertEqual(ev.read_json(root / "run_status.json")["steps"]["capture"], "unavailable")

    def test_full_gate_has_no_loss_or_environment_shortcut(self):
        verdict = {"rival_id": "frontend-design", "verdict": "draw"}
        result = {"phase": "final", "phase_id": "final-1", "rival_verdicts": [verdict]}
        gate_args = {"expected_rival_ids": ["frontend-design"], "expected_phase_id": "final-1"}
        self.assertEqual(ev.evaluate_gate(result, **gate_args)["status"], "pass")
        verdict["verdict"] = "loss"
        self.assertEqual(ev.evaluate_gate(result, **gate_args)["status"], "fail")
        blocked = ev.evaluate_gate(result, [{"code": "blocked_environment"}], **gate_args)
        self.assertEqual(blocked["status"], "blocked_environment")

    def test_missing_capture_runtime_is_unavailable_not_pass(self):
        runtime = ev.probe_browser_runtime()
        self.assertIn(runtime["available"], {True, False})
        if not runtime["available"]:
            self.assertIsNotNone(runtime["unavailable_reason"])
        m = manifest()
        gen = generation(m, "helix-design", "B1")
        tr = trace(m, gen)
        self.assertEqual(ev.validate_record(tr), [])


if __name__ == "__main__":
    unittest.main()
