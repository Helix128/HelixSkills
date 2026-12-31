#!/usr/bin/env python3
"""River-native HelixDesign evaluation record and evidence helpers.

This module never creates a model thread and never invokes an AI CLI.  River
orchestrators create generation/judgment/audit records; these helpers validate,
capture, seal, freeze, unblind, aggregate, score and gate those real records.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import http.server
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
import threading
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import urlparse

SCHEMA_PATH = Path(__file__).with_name("manifest.schema.json")
EVALS_ROOT = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
VERSION = "1.0"
RECORD_DIRS = {
    "generation": "generations",
    "capture": "captures",
    "transfer_trace": "traces",
    "judgment": "judgments",
    "trace_audit": "audits",
}
ID_FIELDS = {
    "generation": "generation_id",
    "capture": "capture_id",
    "transfer_trace": "trace_id",
    "judgment": "judgment_id",
    "trace_audit": "audit_id",
}
AXES = ("base", "type", "color_logic", "layout", "material", "first_viewport")
EXPECTED_RIVAL_IDS = ("frontend-design", "impeccable", "taste-skill")
# Concrete external isolation implementations whose configuration can be checked by
# the two mandatory probes. This helper does not provide any of them.
OFFLINE_ENFORCEMENT_MECHANISMS = frozenset({
    "linux_network_namespace", "macos_sandbox_exec", "freebsd_jail",
})
TRIGGER_ORDER = (
    "craft_mean_diff",
    "tells_diff",
    "floor_items_diff",
    "fidelity_items_or_pin_drift_diff",
    "fidelity_percent_diff_gt_10",
    "diversity_axes_diff",
)
MISSING_OR_INVALID = {
    "missing_generation", "generation_failed", "missing_capture",
    "capture_unavailable", "capture_failed", "sanitization_failed",
    "missing_metric_judgment", "missing_pairwise_judgment", "invalid_judgment",
    "missing_reference_trace", "invalid_reference_trace", "missing_audit",
    "freeze_hash_mismatch", "evidence_not_frozen_before_unblinding",
    "judgment_not_frozen_before_unblinding", "adjudication_multiplicity_invalid",
    "adjudication_trigger_invalid", "offline_designation_invalid",
    "offline_run_missing",
}


class EvaluationError(RuntimeError):
    """A fail-closed protocol error with a stable blocker code."""

    def __init__(self, code: str, message: str, *, scope: str = "phase", evidence_path: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.scope = scope
        self.evidence_path = evidence_path

    def blocker(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "scope": self.scope,
                "evidence_path": self.evidence_path}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    return sha256_bytes(canonical_json_bytes(value))


def sha256_file(path: str | os.PathLike[str]) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def directory_sha256(path: str | os.PathLike[str]) -> str:
    """Hash relative file names, file types and bytes; never follow symlinks."""
    root = Path(path)
    if not root.is_dir():
        raise EvaluationError("generation_failed", f"Output directory is unavailable: {root}")
    entries: list[dict[str, Any]] = []
    for item in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        rel = item.relative_to(root).as_posix()
        if item.is_symlink():
            entries.append({"path": rel, "type": "symlink", "target": os.readlink(item)})
        elif item.is_file():
            entries.append({"path": rel, "type": "file", "sha256": sha256_file(item)})
        elif item.is_dir():
            entries.append({"path": rel, "type": "directory"})
        else:
            entries.append({"path": rel, "type": "unsupported"})
    return sha256_json(entries)


def read_json(path: str | os.PathLike[str]) -> Any:
    def reject_constant(value: str) -> None:
        raise ValueError(f"Non-finite JSON number {value}")
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle, parse_constant=reject_constant)


def write_json(path: str | os.PathLike[str], value: Any) -> Path:
    """Atomically write canonical, reviewable JSON without following a final symlink."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target


def helper_producer() -> dict[str, Any]:
    return {"kind": "implementation_helper", "name": "skills/helix-design/evals/run.py",
            "thread_id": None, "version": VERSION}


def _json_equal(left: Any, right: Any) -> bool:
    # JSON Schema numeric equality is mathematical, while booleans remain distinct.
    numeric = (int, float)
    if isinstance(left, numeric) and not isinstance(left, bool) and isinstance(right, numeric) and not isinstance(right, bool):
        return math.isfinite(left) and math.isfinite(right) and left == right
    return canonical_json_bytes(left) == canonical_json_bytes(right)


class SchemaValidator:
    """Small Draft 2020-12 validator for the features used by manifest.schema.json.

    It deliberately supports the complete checked-in schema, not an arbitrary
    remote schema.  Remote refs are rejected; no network access is performed.
    """

    def __init__(self, root: Mapping[str, Any]):
        self.root = root

    def _resolve(self, ref: str) -> Mapping[str, Any]:
        if not ref.startswith("#/"):
            raise ValueError(f"Only local schema references are supported: {ref}")
        current: Any = self.root
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(current, dict) or part not in current:
                raise ValueError(f"Unresolved schema reference: {ref}")
            current = current[part]
        return current

    @staticmethod
    def _matches_type(value: Any, expected: str) -> bool:
        if expected == "object":
            return isinstance(value, dict)
        if expected == "array":
            return isinstance(value, list)
        if expected == "string":
            return isinstance(value, str)
        if expected == "boolean":
            return isinstance(value, bool)
        if expected == "null":
            return value is None
        if expected == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if expected == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        return False

    def validate(self, instance: Any, schema: Mapping[str, Any] | None = None) -> list[str]:
        errors: list[str] = []
        self._validate(instance, schema or self.root, "$", errors)
        return errors

    def _silent(self, instance: Any, schema: Mapping[str, Any]) -> list[str]:
        errors: list[str] = []
        self._validate(instance, schema, "$", errors)
        return errors

    def _validate(self, value: Any, schema: Mapping[str, Any], path: str,
                  errors: list[str]) -> None:
        if "$ref" in schema:
            self._validate(value, self._resolve(schema["$ref"]), path, errors)
            return
        if "type" in schema:
            expected = schema["type"]
            types = expected if isinstance(expected, list) else [expected]
            if not any(self._matches_type(value, item) for item in types):
                errors.append(f"{path}: expected type {expected}")
                return
        if "const" in schema and not _json_equal(value, schema["const"]):
            errors.append(f"{path}: expected constant {schema['const']!r}")
        if "enum" in schema and not any(_json_equal(value, option) for option in schema["enum"]):
            errors.append(f"{path}: value is not in the allowed enum")
        for subschema in schema.get("allOf", []):
            self._validate(value, subschema, path, errors)
        if "oneOf" in schema:
            branches = [self._silent(value, subschema) for subschema in schema["oneOf"]]
            valid = [index for index, branch_errors in enumerate(branches) if not branch_errors]
            if len(valid) != 1:
                errors.append(f"{path}: matched {len(valid)} oneOf alternatives; expected exactly one")
                if not valid and branches:
                    errors.extend(f"oneOf: {message}" for message in branches[0][:4])
        if "if" in schema:
            if not self._silent(value, schema["if"]):
                self._validate(value, schema.get("then", {}), path, errors)
            elif "else" in schema:
                self._validate(value, schema["else"], path, errors)
        if isinstance(value, dict):
            for name in schema.get("required", []):
                if name not in value:
                    errors.append(f"{path}: missing required property {name}")
            properties = schema.get("properties", {})
            for name, subschema in properties.items():
                if name in value:
                    self._validate(value[name], subschema, f"{path}.{name}", errors)
            known = set(properties)
            additional = schema.get("additionalProperties", True)
            for name, item in value.items():
                if name not in known:
                    if additional is False:
                        errors.append(f"{path}: additional property {name} is forbidden")
                    elif isinstance(additional, dict):
                        self._validate(item, additional, f"{path}.{name}", errors)
        if isinstance(value, list):
            if "minItems" in schema and len(value) < schema["minItems"]:
                errors.append(f"{path}: expected at least {schema['minItems']} items")
            if "maxItems" in schema and len(value) > schema["maxItems"]:
                errors.append(f"{path}: expected at most {schema['maxItems']} items")
            if schema.get("uniqueItems"):
                encoded = [canonical_json_bytes(item) for item in value]
                if len(set(encoded)) != len(encoded):
                    errors.append(f"{path}: items must be unique")
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    self._validate(item, item_schema, f"{path}[{index}]", errors)
        if isinstance(value, str):
            if "minLength" in schema and len(value) < schema["minLength"]:
                errors.append(f"{path}: string is shorter than {schema['minLength']}")
            if "pattern" in schema and re.search(schema["pattern"], value) is None:
                errors.append(f"{path}: string does not match {schema['pattern']}")
            if schema.get("format") == "date-time":
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        raise ValueError("timezone required")
                except ValueError:
                    errors.append(f"{path}: invalid timezone-aware date-time {value!r}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in schema and value < schema["minimum"]:
                errors.append(f"{path}: value is below minimum {schema['minimum']}")
            if "maximum" in schema and value > schema["maximum"]:
                errors.append(f"{path}: value exceeds maximum {schema['maximum']}")


def load_schema(schema: str | os.PathLike[str] | Mapping[str, Any] | None = None) -> Mapping[str, Any]:
    if schema is None:
        return read_json(SCHEMA_PATH)
    if isinstance(schema, Mapping):
        return schema
    return read_json(schema)


def validate_record(record: Any,
                    schema: str | os.PathLike[str] | Mapping[str, Any] | None = None,
                    *, kind: str | None = None) -> list[str]:
    root = load_schema(schema)
    selected = root["$defs"][kind] if kind else root
    return SchemaValidator(root).validate(record, selected)


def assert_valid_record(record: Any,
                        schema: str | os.PathLike[str] | Mapping[str, Any] | None = None,
                        *, kind: str | None = None) -> None:
    errors = validate_record(record, schema, kind=kind)
    if errors:
        raise EvaluationError("invalid_judgment" if isinstance(record, dict) and record.get("kind") == "judgment"
                              else "invalid_scoring_state",
                              "Schema validation failed: " + "; ".join(errors[:12]))


def calculate_expected_counts(briefs: Sequence[str], runs_per_brief: int,
                              included_rivals: int) -> dict[str, Any]:
    participants = 1 + included_rivals
    outputs = len(briefs) * runs_per_brief * participants
    pairs = len(briefs) * included_rivals * runs_per_brief
    return {
        "briefs": list(briefs), "runs_per_brief": runs_per_brief,
        "included_participants": participants, "included_rivals": included_rivals,
        "expected_outputs": outputs, "expected_capture_records": outputs,
        "expected_base_metric_judgments": outputs * 2,
        "max_adjudications_per_output": 1,
        "expected_pairwise_judgments": pairs * 4,
        "expected_traces": len(briefs) * runs_per_brief,
        "expected_trace_audits": len(briefs) * runs_per_brief,
        "expected_offline_runs": 1,
    }


def compute_expected_counts(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Derive R only from the included rival IDs, never from a mutable count cache."""
    counts = manifest["expected_counts"]
    return calculate_expected_counts(counts["briefs"], counts["runs_per_brief"],
                                     len(manifest["included_rivals"]))


def validate_manifest(manifest: Mapping[str, Any],
                      schema: str | os.PathLike[str] | Mapping[str, Any] | None = None) -> list[str]:
    errors = validate_record(manifest, schema, kind="phase_manifest")
    if errors:
        return errors
    counts = dict(manifest["expected_counts"])
    expected = compute_expected_counts(manifest)
    for key, value in expected.items():
        if counts.get(key) != value:
            errors.append(f"expected_counts.{key}: got {counts.get(key)!r}, expected {value!r}")
    participants = manifest["participants"]
    ids = [item["participant_id"] for item in participants]
    if len(set(ids)) != len(ids):
        errors.append("participants: duplicate participant_id")
    included = [item for item in participants if item["availability"] == "included"]
    candidate = [item for item in included if item["role"] == "candidate"]
    if len(candidate) != 1 or candidate[0]["participant_id"] != "helix-design":
        errors.append("participants: exactly one included helix-design candidate is required")
    rivals = sorted(item["participant_id"] for item in included if item["role"] == "rival")
    if sorted(manifest["included_rivals"]) != rivals:
        errors.append("included_rivals does not match included rival participants")
    if not rivals:
        errors.append("at least one included, identifiable rival is required")
    for item in included:
        if not item.get("package_sha256"):
            errors.append(f"{item['participant_id']}: included package_sha256 is required")
        if item["role"] == "rival" and not (item.get("version") or item.get("source_revision")):
            errors.append(f"{item['participant_id']}: rival version or source_revision is required")
    exclusion_reports = manifest["excluded_participants"]
    excluded_ids = {item["participant_id"] for item in exclusion_reports}
    if len(excluded_ids) != len(exclusion_reports):
        errors.append("excluded_participants contains duplicate participant reports")
    for rival_id in EXPECTED_RIVAL_IDS:
        if rival_id not in manifest["included_rivals"] and rival_id not in excluded_ids:
            errors.append(f"{rival_id}: expected rival requires explicit inclusion or an exclusion report")
        if rival_id in manifest["included_rivals"] and rival_id in excluded_ids:
            errors.append(f"{rival_id}: cannot be both included and excluded")
    for item in participants:
        if item["availability"] != "included" and item["participant_id"] not in excluded_ids:
            errors.append(f"{item['participant_id']}: excluded participant requires an absence report")
    if set(manifest["slop_check"]["tell_ids"]) != set(range(1, 27)):
        errors.append("slop_check.tell_ids must be exactly 1..26")
    phase = manifest["phase"]
    briefs = set(counts["briefs"])
    if phase == "final" and briefs != {f"B{i}" for i in range(1, 11)}:
        errors.append("final phase must include exactly B1..B10")
    if phase == "pilot":
        if len(briefs) < 2 or not (briefs & {f"B{i}" for i in range(1, 9)}) or not (briefs & {"B9", "B10"}):
            errors.append("pilot requires at least one open and one pinned brief")
    policy = manifest["generation_policy"]
    if policy["network_mode_default"] != "enabled":
        errors.append("generation_policy.network_mode_default must be enabled")
    designation = policy["offline_designation"]
    if (designation["participant_id"] != "helix-design" or designation["brief_id"] not in briefs
            or not 1 <= designation["run_index"] <= counts["runs_per_brief"]):
        errors.append("offline designation must select one regular included HelixDesign run in 1..N")
    if manifest["frozen"] is not True or not manifest.get("frozen_at"):
        errors.append("phase manifest must be frozen with frozen_at before generation")
    return errors


def extract_brief_sections(text: str) -> dict[str, str]:
    """Extract each complete brief section verbatim from the frozen briefs document."""
    matches = list(re.finditer(r"^## (B(?:10|[1-9]))\.\s.*$", text, re.MULTILINE))
    briefs: dict[str, str] = {}
    for index, match in enumerate(matches):
        brief_id = match.group(1)
        if brief_id in briefs:
            raise EvaluationError("generation_input_leakage", f"Duplicate frozen brief section: {brief_id}")
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        section = text[match.start():end].strip()
        if not section:
            raise EvaluationError("generation_input_leakage", f"Empty frozen brief section: {brief_id}")
        briefs[brief_id] = section
    return briefs


def frozen_brief_texts(manifest: Mapping[str, Any], repo_root: Path = REPO_ROOT) -> dict[str, str]:
    artifact = manifest["briefs"]
    path = Path(artifact["path"])
    if not path.is_absolute():
        path = repo_root / path
    if not path.is_file() or sha256_file(path) != artifact["sha256"]:
        raise EvaluationError("generation_input_leakage", f"Frozen briefs file is missing or hash-mismatched: {path}")
    briefs = extract_brief_sections(path.read_text(encoding="utf-8"))
    missing = set(manifest["expected_counts"]["briefs"]) - set(briefs)
    if missing:
        raise EvaluationError("generation_input_leakage", f"Frozen briefs file lacks required sections: {sorted(missing)}")
    return briefs


def verify_frozen_input_hashes(manifest: Mapping[str, Any], repo_root: Path = REPO_ROOT) -> list[str]:
    errors: list[str] = []
    for name in ("rubric", "briefs", "slop_check", "floor"):
        artifact = manifest[name]
        path = Path(artifact["path"])
        if not path.is_absolute():
            path = repo_root / path
        if not path.is_file():
            errors.append(f"{name}: frozen input is missing: {path}")
        elif sha256_file(path) != artifact["sha256"]:
            errors.append(f"{name}: frozen input hash differs from {path}")
    return errors


def _initial_dependency(phase: str) -> dict[str, Any]:
    return {"status": "not_applicable_pilot" if phase == "pilot" else "fail",
            "corrections_path": None, "tasks_path": None, "matrix_path": None,
            "checked_task_ids": [], "checked_correction_ids": [], "unresolved": [],
            "blockers": [] if phase == "pilot" else ["dependency check not run"]}


def initial_run_status(manifest: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "1.0", "kind": "run_status", "phase": manifest["phase"],
        "phase_id": manifest["phase_id"], "updated_at": utc_now(), "status": "planned",
        "expected_counts": copy.deepcopy(manifest["expected_counts"]),
        "actual": {"outputs_completed": 0, "capture_records_complete": 0,
                   "base_metric_judgments_valid": 0, "actual_adjudications": 0,
                   "pairwise_judgments_valid": 0, "traces_valid": 0, "audits_passed": 0,
                   "offline_runs_passed": 0, "missing": [], "invalid": []},
        "steps": {"generation": "incomplete", "capture": "incomplete", "sealing": "incomplete",
                  "judging": "incomplete", "evidence_freeze": "incomplete", "unblinding": "pending",
                  "audit": "incomplete", "validation": "blocked", "scoring": "incomplete",
                  "offline_run": "missing", "gate": "not_applicable_pilot" if manifest["phase"] == "pilot" else "incomplete"},
        "model_executions": [], "helpers": [], "blockers": [],
        "gate": {"status": "not_applicable_pilot" if manifest["phase"] == "pilot" else "incomplete",
                 "verdicts": [], "corrections_required": False},
        "limitations": ["No model execution has been performed by run.py."],
        "producer": helper_producer(), "dependency_check": _initial_dependency(manifest["phase"]),
    }


def init_phase(phase: str, phase_id: str, date: str, draft: Mapping[str, Any],
               repo_root: str | os.PathLike[str] = REPO_ROOT) -> Path:
    if phase not in {"pilot", "final"}:
        raise EvaluationError("offline_designation_invalid", "Phase must be pilot or final")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", phase_id) is None:
        raise EvaluationError("invalid_scoring_state", "phase_id contains unsafe path characters")
    try:
        parsed_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise EvaluationError("invalid_scoring_state", "date must use YYYY-MM-DD") from exc
    if parsed_date.isoformat() != date:
        raise EvaluationError("invalid_scoring_state", "date must use YYYY-MM-DD")
    root = Path(repo_root).resolve()
    expected_dir = EVALS_ROOT.relative_to(root) if EVALS_ROOT.is_relative_to(root) else Path("skills/helix-design/evals")
    result_dir = expected_dir / "results" / phase / f"{date}-{phase_id}"
    manifest = copy.deepcopy(draft)
    if manifest.get("phase") != phase or manifest.get("phase_id") != phase_id:
        raise EvaluationError("invalid_scoring_state", "Draft phase and phase_id must match init arguments")
    if manifest.get("result_dir") != result_dir.as_posix():
        raise EvaluationError("invalid_scoring_state", f"result_dir must be {result_dir.as_posix()}")
    errors = validate_manifest(manifest) + verify_frozen_input_hashes(manifest, root)
    if errors:
        raise EvaluationError("invalid_scoring_state", "Invalid frozen manifest: " + "; ".join(errors[:16]))
    destination = root / result_dir
    if destination.exists():
        raise EvaluationError("invalid_scoring_state", f"Refusing to reuse a phase directory: {destination}")
    destination.mkdir(parents=True)
    for dirname in RECORD_DIRS.values():
        (destination / dirname).mkdir()
    write_json(destination / "phase_manifest.json", manifest)
    state = {"schema_version": "1.0", "kind": "phase_state", "phase": phase,
             "phase_id": phase_id,
             "key_seal": {"sealed": False, "key_sha256": None, "sealed_at": None,
                          "unblinded_at": None, "unblinding_receipt_sha256": None,
                          "key_location": "external_to_blind_packet"},
             "evidence_freeze": {"frozen": False, "freeze_index_path": None,
                                 "freeze_index_sha256": None, "frozen_at": None}}
    write_json(destination / "phase_state.json", state)
    write_json(destination / "run_status.json", initial_run_status(manifest))
    return destination


def _phase_manifest(phase_dir: str | os.PathLike[str]) -> dict[str, Any]:
    path = Path(phase_dir) / "phase_manifest.json"
    if not path.is_file():
        raise EvaluationError("missing_phase_manifest", f"Missing {path}")
    manifest = read_json(path)
    errors = validate_manifest(manifest)
    if errors:
        raise EvaluationError("invalid_scoring_state", "Invalid manifest: " + "; ".join(errors[:12]))
    return manifest


def _state(phase_dir: str | os.PathLike[str]) -> dict[str, Any]:
    state = read_json(Path(phase_dir) / "phase_state.json")
    errors = validate_record(state, kind="phase_state")
    if errors:
        raise EvaluationError("invalid_scoring_state", "Invalid phase_state: " + "; ".join(errors))
    return state


def _load_record_sets(phase_dir: str | os.PathLike[str]) -> dict[str, list[tuple[Path, dict[str, Any]]]]:
    root = Path(phase_dir)
    result: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
    for kind, dirname in RECORD_DIRS.items():
        path = root / dirname
        records = []
        if path.is_dir():
            for file in sorted(path.glob("*.json")):
                record = read_json(file)
                if not isinstance(record, dict) or record.get("kind") != kind:
                    raise EvaluationError("invalid_scoring_state", f"Wrong record kind in {file}")
                records.append((file, record))
        result[kind] = records
    return result


def _designated(manifest: Mapping[str, Any], generation: Mapping[str, Any]) -> bool:
    designation = manifest["generation_policy"]["offline_designation"]
    return all(generation.get(key) == designation[key]
               for key in ("participant_id", "brief_id", "run_index"))


def _base_states() -> list[dict[str, Any]]:
    return [
        {"image_id": "desktop-first", "state": "desktop-first", "width": 1440, "height": 900, "full_page": False, "action": None},
        {"image_id": "desktop-full", "state": "desktop-full", "width": 1440, "height": 900, "full_page": True, "action": None},
        {"image_id": "mobile-first", "state": "mobile-first", "width": 390, "height": 844, "full_page": False, "action": None},
        {"image_id": "mobile-full", "state": "mobile-full", "width": 390, "height": 844, "full_page": True, "action": None},
    ]


def _extra_state(image_id: str, state: str = "other", action: str | None = "click",
                 width: int = 1440, height: int = 900, full_page: bool = False) -> dict[str, Any]:
    return {"image_id": image_id, "state": state, "width": width, "height": height,
            "full_page": full_page, "action": action, "selector": f'[data-eval-state="{image_id}"]'}


def required_states_for_brief(brief_id: str) -> list[dict[str, Any]]:
    """Deterministic state/viewport matrix; data-eval-* hooks are documented in README."""
    states = _base_states()
    extras = {
        "B1": ["dark", "focus", "empty", "error"],
        "B2": ["error"],
        "B3": ["footnote", "article-index"],
        "B4": ["variant-choice", "purchase-action"],
        "B5": ["case-study", "contact-route"],
        "B6": ["zero-results", "slow-query", "zoom-200"],
        "B7": ["language-switch"],
        "B8": ["cart", "slot-picker", "checkout-error"],
        "B9": ["search", "focus"],
        "B10": [],
    }
    for name in extras.get(brief_id, []):
        state = name if name in {"dark", "focus", "empty", "error", "zero-results", "slow-query",
                                "language-switch", "cart", "slot-picker", "checkout-error"} else "other"
        action = "focus" if name == "focus" else "click"
        if name == "zoom-200":
            state, action = "zoom-200", "zoom"
        states.append(_extra_state(name, state, action))
    if brief_id == "B2":
        states.append(_extra_state("narrow-320", "narrow-320", None, 320, 800))
        states.append(_extra_state("print", "print", "print"))
    return states


def residual_identifier_patterns(extra_identifiers: Iterable[str] = ()) -> list[re.Pattern[str]]:
    tokens = ["helix-design", "frontend-design", "impeccable", "taste-skill", "evals", "rubric",
              "generation_id", "judge_thread_id", "sealed_key", "file://", "/home/", "/Users/"]
    tokens.extend(str(item) for item in extra_identifiers if item)
    return [re.compile(re.escape(token), re.IGNORECASE) for token in sorted(set(tokens), key=len, reverse=True)]


def scan_residual_identifiers(path: str | os.PathLike[str],
                              extra_identifiers: Iterable[str] = ()) -> list[str]:
    """Return residual identifiers, including identifiers in relative file paths."""
    root = Path(path)
    patterns = residual_identifier_patterns(extra_identifiers)
    files = [root] if root.is_file() else [item for item in root.rglob("*") if item.is_file()]
    matches: set[str] = set()
    for file in files:
        relative = file.name if root.is_file() else file.relative_to(root).as_posix()
        for pattern in patterns:
            if pattern.search(relative):
                matches.add(f"path:{relative}:{pattern.pattern}")
        textual = file.suffix.lower() in {".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg",
                                           ".txt", ".md", ".xml", ".map", ".webmanifest"}
        if textual or root.is_file():
            text = file.read_text(encoding="utf-8", errors="ignore")
            for pattern in patterns:
                if pattern.search(text):
                    matches.add(f"content:{relative}:{pattern.pattern}")
    return sorted(matches)


def sanitize_output_copy(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> dict[str, Any]:
    src, dest = Path(source), Path(destination)
    if dest.resolve().is_relative_to(src.resolve()):
        raise EvaluationError("sanitization_failed", "Sanitized destination must not be inside the unblinded source")
    source_hash = directory_sha256(src)
    unsafe_entries: list[str] = []
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    stripped: set[str] = set()
    for item in sorted(src.rglob("*"), key=lambda p: p.relative_to(src).as_posix()):
        relative = item.relative_to(src)
        target = dest / relative
        if item.is_symlink():
            unsafe_entries.append(f"symlink:{relative.as_posix()}")
            continue
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        if not item.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if item.suffix.lower() in {".html", ".htm", ".css", ".js", ".mjs", ".svg", ".xml"}:
            text = item.read_text(encoding="utf-8")
            revised = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
            if revised != text:
                stripped.add("html_comments")
            text = revised
            if item.suffix.lower() in {".html", ".htm", ".svg", ".xml"}:
                revised = re.sub(r"<meta\b[^>]*>", "", text, flags=re.IGNORECASE | re.DOTALL)
                if revised != text:
                    stripped.add("meta_tags")
                text = revised
            if item.suffix.lower() in {".css", ".svg"}:
                revised = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
                if revised != text:
                    stripped.add("style_comments")
                text = revised
            target.write_text(text, encoding="utf-8")
        else:
            shutil.copyfile(item, target)
    sanitized_hash = directory_sha256(dest)
    return {"source_sha256": source_hash, "sanitized_sha256": sanitized_hash,
            "stripped": sorted(stripped), "residual_scan": "pass", "residual_matches": [],
            "method_version": "sanitizer-v1", "_unsafe_entries": unsafe_entries}


def probe_browser_runtime() -> dict[str, Any]:
    if importlib.util.find_spec("playwright") is None:
        return {"name": "python-playwright-chromium", "version": None, "available": False,
                "unavailable_reason": "Python Playwright is not installed; no capture was attempted"}
    try:
        from playwright import __version__  # type: ignore
    except (ImportError, AttributeError):
        __version__ = None
    return {"name": "python-playwright-chromium", "version": __version__,
            "available": True, "unavailable_reason": None}


def _artifact(path: Path, phase_dir: Path) -> dict[str, Any]:
    try:
        display = path.relative_to(phase_dir).as_posix()
    except ValueError:
        display = str(path)
    return {"path": display, "sha256": sha256_file(path), "bytes": path.stat().st_size}


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def _neutral_audit_script() -> str:
    return r"""
() => {
  const visible = e => { const r=e.getBoundingClientRect(), s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'; };
  const rgb = s => { const m=s.match(/rgba?\(([^)]+)\)/); if(!m)return null; const p=m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0],p[1],p[2],p.length>3?p[3]:1]; };
  const lum = c => { const f=x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2]); };
  let minRatio=Infinity;
  for(const e of Array.from(document.querySelectorAll('body *')).filter(visible).slice(0,400)){
    if(!Array.from(e.childNodes).some(n=>n.nodeType===3&&n.textContent.trim()))continue;
    const fg=rgb(getComputedStyle(e).color); if(!fg)continue;
    let p=e,bg=null; while(p&&!bg){const c=rgb(getComputedStyle(p).backgroundColor);if(c&&c[3]>.95)bg=c;p=p.parentElement;}
    if(!bg)bg=[255,255,255,1]; const a=lum(fg),b=lum(bg);minRatio=Math.min(minRatio,(Math.max(a,b)+.05)/(Math.min(a,b)+.05));
  }
  const controls=Array.from(document.querySelectorAll('a,button,input,select,textarea,[tabindex]')).filter(visible);
  const tooSmall=controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<24||r.height<24}).length;
  const missingAlt=Array.from(document.images).filter(i=>!i.hasAttribute('alt')).length;
  return {lang:!!document.documentElement.lang,landmarks:document.querySelectorAll('main,nav,header,footer,[role]').length,
    missingAlt,tooSmall,contrastRatio:Number.isFinite(minRatio)?minRatio:null,
    focusVisible:controls.length>0,reducedMotion:matchMedia('(prefers-reduced-motion: reduce)').matches};
}
"""


def _apply_capture_action(page: Any, spec: Mapping[str, Any]) -> None:
    action = spec.get("action")
    if action is None:
        return
    if action == "print":
        page.emulate_media(media="print")
        return
    if action == "zoom":
        page.evaluate("document.documentElement.style.zoom = '200%'")
        return
    selector = spec.get("selector") or f'[data-eval-state="{spec["image_id"]}"]'
    locator = page.locator(selector).first
    if action == "focus":
        locator.focus()
    elif action == "click":
        locator.click()
    else:
        raise ValueError(f"Unknown deterministic action {action}")


def _capture_with_playwright(sanitized: Path, entry_point: str, generation: Mapping[str, Any],
                             output_dir: Path, phase_dir: Path,
                             steps: Sequence[Mapping[str, Any]], timeout_ms: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from playwright.sync_api import sync_playwright  # type: ignore
    from functools import partial
    handler = partial(_QuietHandler, directory=str(sanitized))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    images: list[dict[str, Any]] = []
    console_errors: list[str] = []
    external_requests: list[str] = []
    audit: dict[str, Any] = {}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                for spec in steps:
                    context = browser.new_context(viewport={"width": spec["width"], "height": spec["height"]},
                                                  reduced_motion="reduce")
                    page = context.new_page()
                    page.set_default_timeout(timeout_ms)
                    def route(route: Any) -> None:
                        url = route.request.url
                        parsed = urlparse(url)
                        local = parsed.hostname in {"127.0.0.1", "localhost"} or parsed.scheme in {"data", "about"}
                        if local:
                            route.continue_()
                        else:
                            external_requests.append(url)
                            route.abort()
                    page.route("**/*", route)
                    page.on("pageerror", lambda error: console_errors.append(str(error)))
                    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                    image_path = output_dir / f'{spec["image_id"]}.png'
                    image = {"image_id": spec["image_id"], "state": spec["state"],
                             "viewport": {"width": spec["width"], "height": spec["height"]},
                             "full_page": spec["full_page"], "path": None, "sha256": None,
                             "bytes": None, "status": "failed", "error": None}
                    try:
                        url = f"http://127.0.0.1:{server.server_port}/{entry_point}"
                        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
                        _apply_capture_action(page, spec)
                        page.screenshot(path=str(image_path), full_page=spec["full_page"], timeout=timeout_ms)
                        image.update(_artifact(image_path, phase_dir))
                        image.update({"status": "captured", "error": None})
                        if spec["image_id"] == "desktop-first":
                            audit = page.evaluate(_neutral_audit_script())
                    except Exception as exc:  # capture failure is evidence, never a pass
                        image["error"] = str(exc)
                    finally:
                        images.append(image)
                        context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    floor_items = []
    def add(item_id: str, status: str, evidence: str) -> None:
        floor_items.append({"item_id": item_id, "status": status, "evidence": evidence})
    if not audit:
        for name in ("lang", "landmarks", "image_alt", "contrast", "target_size", "focus", "reduced_motion"):
            add(name, "unverified", "Desktop-first capture or programmatic check unavailable")
    else:
        add("lang", "pass" if audit["lang"] else "fail", f"lang present={audit['lang']}")
        add("landmarks", "pass" if audit["landmarks"] else "fail", f"landmark elements={audit['landmarks']}")
        add("image_alt", "pass" if not audit["missingAlt"] else "fail", f"missing alt={audit['missingAlt']}")
        ratio = audit["contrastRatio"]
        add("contrast", "unverified" if ratio is None else ("pass" if ratio >= 4.5 else "fail"), f"minimum sampled ratio={ratio}")
        add("target_size", "pass" if not audit["tooSmall"] else "fail", f"controls below 24px={audit['tooSmall']}")
        add("focus", "pass" if audit["focusVisible"] else "unverified", "Programmatic presence check only; keyboard behavior requires the focus state")
        add("reduced_motion", "pass" if audit["reducedMotion"] else "fail", f"reduce media query={audit['reducedMotion']}")
    report = {"floor_items": floor_items, "console_errors": len(console_errors),
              "console_error_messages": sorted(set(console_errors)), "external_requests": sorted(set(external_requests)),
              "reduced_motion_status": next((i["status"] for i in floor_items if i["item_id"] == "reduced_motion"), "unverified"),
              "unavailable_checks": [i["item_id"] for i in floor_items if i["status"] == "unverified"],
              "capture_policy": "local HTTP only; all non-local browser requests aborted and recorded"}
    return images, report


def capture_phase(phase_dir: str | os.PathLike[str], *, timeout_ms: int = 10_000) -> list[dict[str, Any]]:
    root = Path(phase_dir).resolve()
    manifest = _phase_manifest(root)
    state = _state(root)
    if state["key_seal"]["sealed"] or state["evidence_freeze"]["frozen"] or state["key_seal"]["unblinded_at"]:
        raise EvaluationError("invalid_scoring_state", "Cannot capture or rewrite evidence after sealing/freeze/unblinding")
    generations = _load_record_sets(root)["generation"]
    runtime = probe_browser_runtime()
    records = []
    for _, generation in generations:
        errors = validate_record(generation, kind="generation")
        if errors:
            raise EvaluationError("generation_failed", f"Invalid generation record: {errors[:4]}")
        # Hash the internal ID; blind paths never expose the generation ID.
        capture_id = "capture-" + sha256_bytes((manifest["phase_id"] + "\0" + generation["generation_id"]).encode())[:16]
        capture_dir = root / "captures" / capture_id
        sanitized_dir = capture_dir / "sanitized"
        limitations = list(generation.get("limitations", []))
        output = generation.get("output")
        if output and Path(output["dir"]).is_dir():
            sanitization = sanitize_output_copy(output["dir"], sanitized_dir)
            identifiers = [generation["generation_id"], generation["context"]["thread_id"], generation["skill"]["name"]]
            residual = scan_residual_identifiers(sanitized_dir, identifiers) + sanitization.pop("_unsafe_entries", [])
            residual = sorted(set(residual))
            sanitization.update({"residual_scan": "fail" if residual else "pass", "residual_matches": residual})
        else:
            sanitization = {"source_sha256": sha256_bytes(b""), "sanitized_sha256": sha256_bytes(b""),
                            "stripped": [], "residual_scan": "fail",
                            "residual_matches": ["generation output directory unavailable"], "method_version": "sanitizer-v1"}
            limitations.append("Generation output directory is unavailable")
        images: list[dict[str, Any]] = []
        report = {"floor_items": [{"item_id": item, "status": "unverified", "evidence": "No real capture evidence"}
                                  for item in ("lang", "landmarks", "image_alt", "contrast", "target_size", "focus", "reduced_motion")],
                  "console_errors": 0, "console_error_messages": [], "external_requests": [],
                  "reduced_motion_status": "unverified",
                  "unavailable_checks": ["lang", "landmarks", "image_alt", "contrast", "target_size", "focus", "reduced_motion"]}
        status = "failed"
        if sanitization["residual_scan"] == "pass" and output:
            if runtime["available"]:
                try:
                    images, report = _capture_with_playwright(sanitized_dir, output["entry_point"], generation,
                                                              capture_dir, root, required_states_for_brief(generation["brief_id"]),
                                                              timeout_ms)
                    failures = [image for image in images if image["status"] != "captured"]
                    status = "complete" if len(images) == len(required_states_for_brief(generation["brief_id"])) and not failures else "incomplete"
                    if external := report.get("external_requests"):
                        limitations.append(f"External capture requests were blocked and recorded: {len(external)}")
                except Exception as exc:
                    limitations.append(f"Capture runtime failed: {exc}")
                    status = "unavailable"
                    runtime = dict(runtime)
                    runtime.update({"available": False, "unavailable_reason": str(exc)})
            else:
                status = "unavailable"
                limitations.append(runtime["unavailable_reason"])
        if not images:
            images = [{"image_id": spec["image_id"], "state": spec["state"],
                       "viewport": {"width": spec["width"], "height": spec["height"]},
                       "full_page": spec["full_page"], "path": None, "sha256": None, "bytes": None,
                       "status": "unavailable" if status == "unavailable" else "failed",
                       "error": limitations[-1] if limitations else "Capture failed"}
                      for spec in required_states_for_brief(generation["brief_id"])]
        neutral = {"path": f"captures/{capture_id}/neutral-report.json", "sha256": ""}
        neutral_path = root / neutral["path"]
        write_json(neutral_path, report)
        neutral["sha256"] = sha256_file(neutral_path)
        record = {"schema_version": "1.0", "kind": "capture", "capture_id": capture_id,
                  "phase": generation["phase"], "phase_id": generation["phase_id"],
                  "brief_id": generation["brief_id"], "generation_id": generation["generation_id"],
                  "captured_at": utc_now(),
                  "capture_command": f"python3 skills/helix-design/evals/run.py capture --phase-dir {root}",
                  "runtime": runtime, "images": images, "sanitization": sanitization,
                  "neutral_checks": {key: report[key] for key in ("floor_items", "console_errors", "external_requests",
                                                                  "reduced_motion_status", "unavailable_checks")} | neutral,
                  "status": status, "limitations": sorted(set(str(item) for item in limitations if item)),
                  "producer": helper_producer()}
        errors = validate_record(record, kind="capture")
        if errors:
            raise EvaluationError("capture_failed", f"Internal capture record invalid: {errors[:8]}")
        write_json(root / "captures" / f"{capture_id}.json", record)
        records.append(record)
    run_status_path = root / "run_status.json"
    run_status = read_json(run_status_path) if run_status_path.is_file() else initial_run_status(manifest)
    run_status.update({"updated_at": utc_now(), "status": "capturing"})
    run_status["steps"]["capture"] = ("complete" if len(records) == manifest["expected_counts"]["expected_capture_records"]
                                      and all(item["status"] == "complete" for item in records)
                                      else "unavailable" if any(item["status"] == "unavailable" for item in records)
                                      else "incomplete")
    write_json(run_status_path, run_status)
    return records


def _scores(judgment: Mapping[str, Any]) -> Mapping[str, Any]:
    if "craft" in judgment and "tells" in judgment and "fidelity" in judgment:
        return judgment
    if "scores" in judgment and isinstance(judgment["scores"], Mapping):
        return judgment["scores"]
    return judgment["metric"]["scores"]


def craft_mean(judgment_or_scores: Mapping[str, Any]) -> float:
    scores = _scores(judgment_or_scores)
    craft = scores["craft"]
    return sum(float(craft[name]) for name in
               ("type_pairing", "spacing_system", "state_design", "microcopy", "memorable_detail")) / 5.0


def _fidelity_signature(scores: Mapping[str, Any]) -> tuple[Any, ...]:
    fidelity = scores["fidelity"]
    items = tuple((list_name,
                   tuple(sorted((item["id"], item["met"]) for item in fidelity[list_name])))
                  for list_name in ("constraints", "must_show"))
    counts = tuple(fidelity[name] for name in
                   ("constraints_met", "constraints_total", "must_show_met", "must_show_total"))
    return items, counts, fidelity["pin_drift"]


def disagreement_triggers(j1: Mapping[str, Any], j2: Mapping[str, Any]) -> list[str]:
    """Return the complete deterministic ADJ trigger list in stable order."""
    left, right = _scores(j1), _scores(j2)
    triggers: set[str] = set()
    if abs(craft_mean(left) - craft_mean(right)) > 1.0:
        triggers.add("craft_mean_diff")
    if abs(left["tells"]["count"] - right["tells"]["count"]) >= 3:
        triggers.add("tells_diff")
    if any(set(left["floor"][name]) != set(right["floor"][name])
           for name in ("failed_items", "unverified_items")):
        triggers.add("floor_items_diff")
    if _fidelity_signature(left) != _fidelity_signature(right):
        triggers.add("fidelity_items_or_pin_drift_diff")
    if abs(float(left["fidelity"]["percent"]) - float(right["fidelity"]["percent"])) > 10.0:
        triggers.add("fidelity_percent_diff_gt_10")
    if (any(left["diversity_axes"][axis] != right["diversity_axes"][axis] for axis in AXES)
            or set(left["diversity_axes"]["brief_forced_axes"]) != set(right["diversity_axes"]["brief_forced_axes"])):
        triggers.add("diversity_axes_diff")
    return [name for name in TRIGGER_ORDER if name in triggers]


def _require_valid_base(j1: Mapping[str, Any], j2: Mapping[str, Any]) -> None:
    if j1.get("status", "valid") != "valid" or j2.get("status", "valid") != "valid":
        raise EvaluationError("invalid_judgment", "J1 and J2 must both be valid before aggregation")
    if {j1.get("judge_slot", "J1"), j2.get("judge_slot", "J2")} != {"J1", "J2"}:
        raise EvaluationError("missing_metric_judgment", "Exactly one J1 and one J2 are required")
    if "metric" in j1 and "metric" in j2 and j1["metric"].get("label") != j2["metric"].get("label"):
        raise EvaluationError("missing_metric_judgment", "J1 and J2 labels differ")


def fidelity_errors(record: Mapping[str, Any], brief_id: str | None = None) -> list[str]:
    """Cross-check item evidence, counts and percent; a pin drift normalizes to 0."""
    try:
        if "fidelity" in record:
            fidelity = record["fidelity"]
        elif "scores" in record:
            fidelity = record["scores"]["fidelity"]
        else:
            fidelity = record["metric"]["scores"]["fidelity"]
        brief_id = brief_id or record.get("brief_id")
        errors: list[str] = []
        for plural, met_name, total_name in (("constraints", "constraints_met", "constraints_total"),
                                             ("must_show", "must_show_met", "must_show_total")):
            items = fidelity[plural]
            ids = [item["id"] for item in items]
            if len(ids) != len(set(ids)):
                errors.append(f"{plural}: duplicate requirement IDs")
            met = sum(item["met"] is True for item in items)
            if fidelity[met_name] != met:
                errors.append(f"{met_name}={fidelity[met_name]}, but item evidence has {met}")
            if fidelity[total_name] != len(items):
                errors.append(f"{total_name}={fidelity[total_name]}, but item evidence has {len(items)}")
        total = fidelity["constraints_total"] + fidelity["must_show_total"]
        met = fidelity["constraints_met"] + fidelity["must_show_met"]
        if total <= 0:
            errors.append("fidelity requires at least one constraint/must-show item")
            return errors
        expected = 100.0 * met / total
        drift = fidelity["pin_drift"]
        pinned = brief_id in {"B9", "B10"}
        if pinned and drift:
            expected = 0.0
        elif not pinned and drift:
            errors.append("pin_drift is applicable only to B9/B10")
        if not math.isclose(float(fidelity["percent"]), expected, rel_tol=0.0, abs_tol=1e-9):
            errors.append(f"fidelity.percent={fidelity['percent']} is inconsistent with item/count/pin evidence; expected {expected:g}")
        if fidelity["percent"] == 100 and (met != total or drift):
            errors.append("100% requires every item met and no pin drift")
        return errors
    except (KeyError, TypeError, ValueError) as exc:
        return [f"Malformed fidelity evidence: {exc}"]


def _semantic_judgment_errors(record: Mapping[str, Any]) -> list[str]:
    if record.get("judgment_type") != "metric":
        return []
    return fidelity_errors(record)


def aggregate_metric_judgments(j1: Mapping[str, Any], j2: Mapping[str, Any],
                               adj: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Apply scalar means or the fully authoritative ADJ, never a majority vote."""
    for record in (j1, j2) + ((adj,) if adj is not None else ()):
        errors = _semantic_judgment_errors(record)
        if errors:
            raise EvaluationError("invalid_judgment",
                                  f"Fidelity evidence is inconsistent for {record.get('judgment_id', 'metric')}: {errors}")
    _require_valid_base(j1, j2)
    triggers = disagreement_triggers(j1, j2)
    if triggers:
        if adj is None or adj.get("status") != "valid":
            raise EvaluationError("adjudication_multiplicity_invalid",
                                  "A valid ADJ is required for triggered disagreement: " + ", ".join(triggers))
        if adj.get("judge_slot") != "ADJ":
            raise EvaluationError("adjudication_multiplicity_invalid", "Adjudicator slot must be ADJ")
        if set(adj.get("adjudication_triggers", [])) != set(triggers):
            raise EvaluationError("adjudication_trigger_invalid",
                                  "ADJ trigger list must exactly match the deterministic trigger list")
        if "metric" in j1 and adj.get("metric", {}).get("label") != j1["metric"].get("label"):
            raise EvaluationError("adjudication_multiplicity_invalid", "ADJ label differs from J1/J2")
        return {"scores": copy.deepcopy(_scores(adj)), "adjudication_triggers": triggers,
                "source": "ADJ", "observations": [copy.deepcopy(j1), copy.deepcopy(j2), copy.deepcopy(adj)]}
    if adj is not None:
        raise EvaluationError("adjudication_multiplicity_invalid", "ADJ is forbidden when no trigger holds")
    left, right = copy.deepcopy(_scores(j1)), copy.deepcopy(_scores(j2))
    scores = left
    for name in ("count",):
        scores["tells"][name] = (left["tells"][name] + right["tells"][name]) / 2.0
    scores["floor"]["violations"] = (left["floor"]["violations"] + right["floor"]["violations"]) / 2.0
    scores["fidelity"]["percent"] = (float(left["fidelity"]["percent"]) + float(right["fidelity"]["percent"])) / 2.0
    for name in ("type_pairing", "spacing_system", "state_design", "microcopy", "memorable_detail"):
        scores["craft"][name] = (left["craft"][name] + right["craft"][name]) / 2.0
    return {"scores": scores, "adjudication_triggers": [], "source": "J1_J2_MEAN",
            "observations": [copy.deepcopy(j1), copy.deepcopy(j2)]}


# Short, discoverable alias for orchestration code and direct helper tests.
aggregate_metrics = aggregate_metric_judgments


def _one_valid_retry(records: Sequence[Mapping[str, Any]], *, scope: str) -> Mapping[str, Any]:
    """Select one valid record, retaining at most one pre-freeze invalid retry record."""
    valid = [record for record in records if record.get("status") == "valid"]
    if len(valid) != 1 or len(records) > 2:
        raise EvaluationError("invalid_judgment",
                              f"{scope}: exactly one valid record and at most one retained invalid original are allowed")
    if any(record.get("invalid_reason") is not None for record in valid):
        raise EvaluationError("invalid_judgment", f"{scope}: valid judgment has invalid_reason")
    for invalid in (record for record in records if record not in valid):
        for field in ("packet_sha256", "rubric_version", "rubric_sha256", "judge_model",
                      "judge_effort", "judge_context_window"):
            if invalid.get(field) != valid[0].get(field):
                raise EvaluationError("invalid_judgment", f"{scope}: retry changed frozen packet/judge configuration")
    if any(record.get("status") != "invalid" or record.get("invalid_reason") is None
           for record in records if record not in valid):
        raise EvaluationError("invalid_judgment", f"{scope}: malformed retry record or missing invalid reason")
    return valid[0]


def pair_slot_verdict(slot_records: Sequence[Mapping[str, Any]], *,
                      pair_id: str | None = None, judge_slot: str | None = None) -> str:
    """Return the favored opaque label or 'tie'; invalid ordered evidence is a blocker."""
    if not slot_records:
        raise EvaluationError("missing_pairwise_judgment", "A judge slot has no ordered judgments")
    actual_pair = slot_records[0]["pairwise"]["pair_id"] if pair_id is None else pair_id
    actual_slot = slot_records[0]["judge_slot"] if judge_slot is None else judge_slot
    by_order: dict[str, list[Mapping[str, Any]]] = {"AB": [], "BA": []}
    for record in slot_records:
        if record.get("judgment_type") != "pairwise" or record.get("judge_slot") != actual_slot:
            raise EvaluationError("invalid_judgment", f"{actual_pair}: wrong pairwise slot")
        pair = record["pairwise"]
        if pair["pair_id"] != actual_pair or pair["order"] not in by_order:
            raise EvaluationError("invalid_judgment", f"{actual_pair}: wrong pair or order")
        by_order[pair["order"]].append(record)
    choices: list[str] = []
    for order, records in by_order.items():
        if not records:
            raise EvaluationError("missing_pairwise_judgment", f"{actual_pair}/{actual_slot}/{order} is missing")
        record = _one_valid_retry(records, scope=f"{actual_pair}/{actual_slot}/{order}")
        pair = record["pairwise"]
        if pair["decision"] == "invalid":
            raise EvaluationError("invalid_judgment", f"{actual_pair}/{actual_slot}/{order} has invalid decision")
        if pair["decision"] == "tie":
            choices.append("tie")
        elif pair["decision"] == "first":
            choices.append(pair["first_label"])
        elif pair["decision"] == "second":
            choices.append(pair["second_label"])
        else:
            raise EvaluationError("invalid_judgment", f"{actual_pair}: unknown decision")
    return choices[0] if choices[0] == choices[1] and choices[0] != "tie" else "tie"


def resolve_pair_verdict(pair_records: Sequence[Mapping[str, Any]], helix_label: str,
                         rival_label: str) -> dict[str, Any]:
    if not pair_records:
        raise EvaluationError("missing_pairwise_judgment", "Pair has no judgments")
    pair_id = pair_records[0]["pairwise"]["pair_id"]
    for record in pair_records:
        pair = record["pairwise"]
        expected = (helix_label, rival_label) if pair["order"] == "AB" else (rival_label, helix_label)
        if (pair["first_label"], pair["second_label"]) != expected:
            raise EvaluationError("invalid_judgment", f"{pair_id}: ordered labels differ from the sealed AB/BA mapping")
    slots = {slot: [record for record in pair_records if record.get("judge_slot") == slot]
             for slot in ("J1", "J2")}
    if any(record.get("judge_slot") not in slots for record in pair_records):
        raise EvaluationError("adjudication_multiplicity_invalid", "ADJ is not a pairwise judge slot")
    slot_verdicts = {slot: pair_slot_verdict(records, pair_id=pair_id, judge_slot=slot)
                     for slot, records in slots.items()}
    if len(set(slot_verdicts.values())) == 1:
        winner = slot_verdicts["J1"]
    else:
        winner = "tie"
    if winner == helix_label:
        verdict = "helix"
    elif winner == rival_label:
        verdict = "rival"
    else:
        verdict = "tie"
    return {"pair_id": pair_id, "verdict": verdict, "winning_label": winner,
            "slot_verdicts": slot_verdicts}


def compare_pair_orders(helix_label: str, rival_label: str,
                        pair_records: Sequence[Mapping[str, Any]]) -> str:
    return resolve_pair_verdict(pair_records, helix_label, rival_label)["verdict"]


def parse_hue_degrees(value: Any) -> float | None:
    """Parse an explicit hue without guessing hue meaning from arbitrary color labels."""
    if isinstance(value, bool) or value is None:
        return None
    text = str(value).strip().lower()
    direct = re.fullmatch(r"(?:hue\s*[:=]?\s*)?(-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*(?:deg|°)?", text)
    if direct:
        return float(direct.group(1)) % 360
    hsl = re.match(r"hsla?\(\s*(-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(?:deg)?(?:\s|,)", text)
    if hsl:
        return float(hsl.group(1)) % 360
    oklch = re.match(r"oklch\(\s*([^)]+)\)", text)
    if oklch:
        components = re.split(r"[\s,/]+", oklch.group(1).strip())
        if len(components) >= 3:
            try:
                return float(components[2].removesuffix("deg")) % 360
            except ValueError:
                return None
    return None


def circular_hue_distance(left: float, right: float) -> float:
    return abs((left - right + 180.0) % 360.0 - 180.0)


def diversity_axis_matches(axis: str, left: Any, right: Any) -> bool:
    if axis == "color_logic":
        left_hue, right_hue = parse_hue_degrees(left), parse_hue_degrees(right)
        if left_hue is not None and right_hue is not None:
            return circular_hue_distance(left_hue, right_hue) <= 30.0
        if (left_hue is None) != (right_hue is None):
            return False
    return left == right


def diversity_metrics(observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Compute cross-brief HITs and mean matches, excluding brief-forced axes."""
    pair_matches: dict[tuple[int, int], int] = {}
    hit_pairs: list[tuple[int, int]] = []
    graph: dict[int, set[int]] = {index: set() for index in range(len(observations))}
    for i, j in itertools.combinations(range(len(observations)), 2):
        left, right = observations[i], observations[j]
        if left["brief_id"] == right["brief_id"]:
            continue
        a, b = _scores(left)["diversity_axes"], _scores(right)["diversity_axes"]
        forced = set(a["brief_forced_axes"]) | set(b["brief_forced_axes"])
        matches = sum(axis not in forced and diversity_axis_matches(axis, a[axis], b[axis]) for axis in AXES)
        pair_matches[i, j] = matches
        if matches >= 3:
            graph[i].add(j)
            graph[j].add(i)
        if matches >= 4:
            hit_pairs.append((i, j))
    cliques: list[set[int]] = []
    def bronk(r: set[int], p: set[int], x: set[int]) -> None:
        if not p and not x:
            if len(r) >= 3:
                cliques.append(r)
            return
        for vertex in list(p):
            neighbours = graph[vertex]
            bronk(r | {vertex}, p & neighbours, x & neighbours)
            p.remove(vertex)
            x.add(vertex)
    # Graph edges represent cross-brief comparisons meeting the group-HIT threshold.
    bronk(set(), set(graph), set())
    group_hits: list[list[int]] = []
    for clique in cliques:
        vertices = sorted(clique)
        if len({observations[index]["brief_id"] for index in vertices}) < 3:
            continue
        edges = list(itertools.combinations(vertices, 2))
        if all(pair_matches.get(tuple(sorted(edge)), 0) >= 3 for edge in edges):
            # A group HIT is not double-counted when it already contains a pair HIT.
            if not any(tuple(sorted(edge)) in hit_pairs for edge in edges):
                group_hits.append(vertices)
    return {"hit_count": len(hit_pairs) + len(group_hits),
            "pair_hits": [[observations[i]["generation_id"], observations[j]["generation_id"]] for i, j in hit_pairs],
            "group_hits": [[observations[index]["generation_id"] for index in group] for group in group_hits],
            "mean_matching_axes": (sum(pair_matches.values()) / len(pair_matches)) if pair_matches else 0.0,
            "cross_brief_pairs": len(pair_matches)}


def tell_band(mean: float) -> int:
    if mean < 2:
        return 0
    if mean < 4:
        return 1
    if mean < 7:
        return 2
    return 3


def _pinned_percent_and_drift(run: Any) -> tuple[float, bool]:
    scores = _scores(run) if isinstance(run, Mapping) and ("metric" in run or "scores" in run) else run
    fidelity = scores["fidelity"] if isinstance(scores, Mapping) and "fidelity" in scores else scores
    return float(fidelity["percent"]), bool(fidelity["pin_drift"])


def score_rival(candidate: Mapping[str, Any], rival: Mapping[str, Any],
                pair_stats: Mapping[str, Any],
                pinned_runs: Mapping[str, Sequence[Any]]) -> dict[str, Any]:
    """Stateless implementation of the frozen five-condition full verdict."""
    pinned_failure = False
    pinned_ok = True
    for brief_id in ("B9", "B10"):
        runs = list(pinned_runs.get(brief_id, []))
        observed = [_pinned_percent_and_drift(run) for run in runs]
        fidelity_invalid = any(fidelity_errors(run, brief_id) for run in runs)
        pinned_failure = pinned_failure or fidelity_invalid or any(drift for _, drift in observed)
        pinned_ok = pinned_ok and len([percent for percent, drift in observed if percent == 100 and not drift]) >= 2
    conditions = {
        "tells": (candidate["mean_tells"] <= rival["mean_tells"] - 1.5
                  or tell_band(candidate["mean_tells"]) < tell_band(rival["mean_tells"])
                  or (candidate["mean_tells"] == rival["mean_tells"]
                      and candidate["mean_floor"] < rival["mean_floor"])),
        "floor": candidate["mean_floor"] <= rival["mean_floor"],
        "fidelity": candidate["mean_fidelity"] >= rival["mean_fidelity"] and pinned_ok and not pinned_failure,
        "diversity": candidate["hit_count"] == 0 and candidate["mean_matching_axes"] < rival["mean_matching_axes"],
        "craft_pair_wins": (candidate["mean_craft"] >= rival["mean_craft"] - 0.3
                            and pair_stats["helix_brief_wins"] >= 6),
    }
    held = sum(conditions.values())
    verdict = "loss" if pinned_failure or held <= 3 else ("win" if held == 5 else "draw")
    return {"verdict": verdict, "conditions": conditions, "pinned_failure": pinned_failure,
            "pair_stats": copy.deepcopy(dict(pair_stats)),
            "scores": {"candidate": {name: candidate[name] for name in
                                     ("mean_tells", "mean_floor", "mean_fidelity", "mean_craft", "hit_count", "mean_matching_axes")},
                       "rival": {name: rival[name] for name in
                                 ("mean_tells", "mean_floor", "mean_fidelity", "mean_craft", "hit_count", "mean_matching_axes")}},
            "blockers": ["pinned_failure"] if pinned_failure else []}


full_rival_verdict = score_rival


TASK_RE = re.compile(r"^- \[([ xX])\] (T[0-9]+):\s*(.*)$")


def parse_tasks(tasks_path: str | os.PathLike[str]) -> dict[str, dict[str, Any]]:
    tasks: dict[str, dict[str, Any]] = {}
    for line in Path(tasks_path).read_text(encoding="utf-8").splitlines():
        match = TASK_RE.match(line)
        if not match:
            continue
        mark, task_id, description = match.groups()
        fields: dict[str, str] = {}
        depends: list[str] = []
        for segment in description.split("|"):
            if ":" not in segment:
                continue
            key, value = segment.split(":", 1)
            key, value = key.strip().lower().replace("-", "_"), value.strip()
            fields[key] = value
        if fields.get("depends", "-") != "-":
            depends = re.findall(r"\b(?:T[0-9]+|PILOT-C[0-9]+)\b", fields["depends"])
        tasks[task_id] = {"task_id": task_id, "completed": mark.lower() == "x",
                          "depends": depends, "fields": fields, "raw": line}
        if task_id == "T502" and re.search(r"\bPILOT-C[0-9]+\b", fields.get("depends", "")):
            tasks[task_id]["correction_id_in_dag"] = True
    return tasks


def _not_applicable_dependency(tasks_path: Any = None, corrections_path: Any = None,
                               matrix_path: Any = None) -> dict[str, Any]:
    return {"status": "not_applicable_pilot", "corrections_path": corrections_path,
            "tasks_path": tasks_path, "matrix_path": matrix_path,
            "checked_task_ids": [], "checked_correction_ids": [], "unresolved": [], "blockers": []}


def verify_dependency_check(tasks_path: str | os.PathLike[str],
                            pilot_corrections_path: str | os.PathLike[str],
                            final_matrix_path: str | os.PathLike[str],
                            *, final_phase_id: str | None = None) -> dict[str, Any]:
    """Validate T501 correction registration and T502's read-only dependency/matrix proof."""
    report = {"status": "fail", "corrections_path": str(pilot_corrections_path),
              "tasks_path": str(tasks_path), "matrix_path": str(final_matrix_path),
              "checked_task_ids": [], "checked_correction_ids": [], "unresolved": [], "blockers": []}
    blockers: list[str] = report["blockers"]
    unresolved: set[str] = set()
    def block(code: str, correction_id: str | None = None) -> None:
        if code not in blockers:
            blockers.append(code)
        if correction_id:
            unresolved.add(correction_id)
    try:
        correction_manifest = read_json(pilot_corrections_path)
        errors = validate_record(correction_manifest, kind="correction_manifest")
        if errors:
            block("correction_unresolved")
            correction_manifest = {"phase_id": "", "corrections": []}
    except (OSError, ValueError, json.JSONDecodeError):
        block("correction_unresolved")
        correction_manifest = {"phase_id": "", "corrections": []}
    try:
        tasks = parse_tasks(tasks_path)
    except OSError:
        tasks = {}
        block("correction_task_missing_in_dag")
    if "T502" not in tasks:
        block("correction_task_missing_in_dag", "T502")
        t502_depends: list[str] = []
    else:
        t502_depends = tasks["T502"]["depends"]
        if tasks["T502"].get("correction_id_in_dag"):
            block("correction_id_in_dag", "T502")
    try:
        matrix = read_json(final_matrix_path)
        errors = validate_record(matrix, kind="correction_matrix")
        if errors:
            block("correction_matrix_mismatch")
            matrix = {"phase_id": "", "pilot_phase_id": "", "entries": []}
    except (OSError, ValueError, json.JSONDecodeError):
        block("correction_matrix_missing")
        matrix = {"phase_id": "", "pilot_phase_id": "", "entries": []}
    corrections = correction_manifest.get("corrections", [])
    report["checked_task_ids"] = sorted(item.get("task_id", "") for item in corrections)
    report["checked_correction_ids"] = sorted(item.get("correction_id", "") for item in corrections)
    correction_by_id = {item.get("correction_id"): item for item in corrections}
    if len(correction_by_id) != len(corrections) or len({item.get("task_id") for item in corrections}) != len(corrections):
        block("correction_unresolved")
    entries = matrix.get("entries", [])
    entry_by_id = {item.get("correction_id"): item for item in entries}
    if len(entry_by_id) != len(entries) or len({item.get("task_id") for item in entries}) != len(entries):
        block("correction_matrix_mismatch")
    if correction_manifest.get("phase_id") != matrix.get("pilot_phase_id"):
        block("correction_matrix_mismatch")
    if final_phase_id is not None and matrix.get("phase_id") != final_phase_id:
        block("correction_matrix_mismatch")
    if set(correction_by_id) != set(entry_by_id):
        block("correction_matrix_mismatch")
    for task_id, task in tasks.items():
        if re.search(r"PILOT-C[0-9]+", task_id) or any(str(dep).startswith("PILOT-C") for dep in task["depends"]):
            block("correction_id_in_dag", task_id)
    if tasks_path and Path(tasks_path).is_file() and re.search(
            r"^- \[[ xX]\] PILOT-C[0-9]+:", Path(tasks_path).read_text(encoding="utf-8"), re.MULTILINE):
        block("correction_id_in_dag")
    for correction_id, correction in correction_by_id.items():
        task_id = correction.get("task_id")
        if not correction.get("evidence") or not correction.get("owner_files") or not correction.get("acceptance"):
            block("correction_unresolved", correction_id)
        if not correction_id or not task_id:
            block("correction_unresolved")
            continue
        task = tasks.get(task_id)
        if task is None or task_id not in t502_depends:
            block("correction_task_missing_in_dag", correction_id)
            continue
        if not task["completed"]:
            block("correction_task_incomplete", correction_id)
        fields = task["fields"]
        dag_qa = fields.get("independent_qa") or fields.get("qa")
        if dag_qa is not None and "passed" not in dag_qa.lower():
            block("correction_qa_missing", correction_id)
        entry = entry_by_id.get(correction_id)
        if not entry or entry.get("task_id") != task_id:
            block("correction_matrix_mismatch", correction_id)
            continue
        if (entry.get("task_status") != "completed" or entry.get("independent_qa_status") != "passed"
                or not entry.get("qa_evidence") or not entry.get("linked_result")):
            block("correction_qa_missing" if entry.get("independent_qa_status") != "passed" or not entry.get("qa_evidence")
                  else "correction_matrix_mismatch", correction_id)
        if fields.get("qa_evidence") and fields["qa_evidence"] != entry.get("qa_evidence"):
            block("correction_matrix_mismatch", correction_id)
    report["unresolved"] = sorted(unresolved)
    report["status"] = "pass" if not blockers and not report["unresolved"] else "fail"
    if not corrections:
        # Empty findings are a real valid result, but mandatory files still must match and the DAG must parse.
        report["checked_task_ids"] = []
        report["checked_correction_ids"] = []
        report["unresolved"] = []
        if entries:
            report["status"] = "fail"
            if "correction_matrix_mismatch" not in blockers:
                blockers.append("correction_matrix_mismatch")
    return report


def _expected_generation_keys(manifest: Mapping[str, Any]) -> set[tuple[str, str, int]]:
    counts = manifest["expected_counts"]
    participants = ["helix-design", *manifest["included_rivals"]]
    return {(participant, brief, run) for participant in participants for brief in counts["briefs"]
            for run in range(1, counts["runs_per_brief"] + 1)}


def _resolve_phase_path(phase_dir: Path, value: str | None) -> Path | None:
    if value is None:
        return None
    path = Path(value)
    return path if path.is_absolute() else phase_dir / path


def _update_operational_status(phase_dir: Path, *, status: str | None = None,
                               steps: Mapping[str, str] | None = None) -> None:
    path = phase_dir / "run_status.json"
    manifest = _phase_manifest(phase_dir)
    run_status = read_json(path) if path.is_file() else initial_run_status(manifest)
    if status:
        run_status["status"] = status
    if steps:
        run_status["steps"].update(steps)
    run_status["updated_at"] = utc_now()
    write_json(path, run_status)


def seal_labels_and_pairs(phase_dir: str | os.PathLike[str], label_seed: str,
                          key_path: str | os.PathLike[str]) -> str:
    root = Path(phase_dir).resolve()
    key_file = Path(key_path).resolve()
    manifest = _phase_manifest(root)
    state = _state(root)
    if state["key_seal"]["sealed"] or state["evidence_freeze"]["frozen"] or state["key_seal"]["unblinded_at"]:
        raise EvaluationError("invalid_scoring_state", "Labels can be sealed only once, before freeze and judging")
    if key_file.is_relative_to(root):
        raise EvaluationError("sealed_key_accessed", "The key must be outside the entire phase/blind/judge directory")
    key_file.parent.mkdir(parents=True, exist_ok=True)
    records = _load_record_sets(root)
    if records["judgment"]:
        raise EvaluationError("invalid_scoring_state", "Cannot seal after judgment records exist")
    if records["trace_audit"]:
        raise EvaluationError("invalid_scoring_state", "Audits are forbidden before sealed evidence is unblinded")
    generation_records = [record for _, record in records["generation"]]
    for path, record in records["generation"] + records["capture"]:
        kind = record["kind"]
        errors = validate_record(record, kind=kind)
        if errors:
            raise EvaluationError("generation_failed" if kind == "generation" else "capture_failed",
                                  f"Invalid record {path}: {errors[:6]}")
    actual_keys = {(record["participant_id"], record["brief_id"], record["run_index"])
                   for record in generation_records}
    if len(generation_records) != len(actual_keys) or actual_keys != _expected_generation_keys(manifest):
        raise EvaluationError("missing_generation", "Generation tuples do not exactly match the frozen expected counts")
    capture_by_generation = {record["generation_id"]: record for _, record in records["capture"]}
    if (len(capture_by_generation) != len(generation_records)
            or set(capture_by_generation) != {record["generation_id"] for record in generation_records}
            or any(record["status"] != "complete" for record in capture_by_generation.values())):
        raise EvaluationError("missing_capture", "Every generation must have exactly one complete capture before sealing")
    if any(generation["execution"]["runtime_status"] != "completed" for generation in generation_records):
        raise EvaluationError("generation_failed", "Every generation must be completed before sealing")
    rng = random.Random(str(label_seed))
    by_brief: dict[str, list[dict[str, Any]]] = {}
    for generation in generation_records:
        by_brief.setdefault(generation["brief_id"], []).append(generation)
    labels: dict[str, str] = {}
    public_labels: dict[str, list[str]] = {}
    used: set[str] = set()
    for brief_id in sorted(by_brief):
        public_labels[brief_id] = []
        for generation in sorted(by_brief[brief_id], key=lambda r: (r["participant_id"], r["run_index"])):
            while True:
                label = "O" + f"{rng.getrandbits(80):020x}"
                if label not in used:
                    used.add(label)
                    break
            labels[generation["generation_id"]] = label
            public_labels[brief_id].append(label)
    pairs: list[dict[str, Any]] = []
    public_pairs: list[dict[str, Any]] = []
    for brief_id in sorted(by_brief):
        for rival_id in sorted(manifest["included_rivals"]):
            helix = sorted((g for g in by_brief[brief_id] if g["participant_id"] == "helix-design"),
                           key=lambda g: g["run_index"])
            rival = sorted((g for g in by_brief[brief_id] if g["participant_id"] == rival_id),
                           key=lambda g: g["run_index"])
            rng.shuffle(rival)
            if len(helix) != len(rival):
                raise EvaluationError("missing_generation", f"Cannot pair {brief_id}/{rival_id} one-to-one")
            for candidate, comparison in zip(helix, rival):
                pair_id = "P" + f"{rng.getrandbits(64):016x}"
                pair = {"pair_id": pair_id, "brief_id": brief_id, "rival_id": rival_id,
                        "helix_generation_id": candidate["generation_id"],
                        "rival_generation_id": comparison["generation_id"],
                        "helix_label": labels[candidate["generation_id"]],
                        "rival_label": labels[comparison["generation_id"]]}
                pairs.append(pair)
                public_pairs.append({key: pair[key] for key in
                                     ("pair_id", "brief_id", "helix_label", "rival_label")})
    expected_pairs = len(manifest["expected_counts"]["briefs"]) * len(manifest["included_rivals"]) * manifest["expected_counts"]["runs_per_brief"]
    if len(pairs) != expected_pairs:
        raise EvaluationError("missing_generation", f"Expected {expected_pairs} sealed pairs, got {len(pairs)}")
    blind_manifest = {"schema_version": "1.0", "phase": manifest["phase"], "phase_id": manifest["phase_id"],
                      "labels": public_labels, "pairs": public_pairs, "orders": ["AB", "BA"],
                      "packets": {}, "pair_packets": {}}
    write_json(root / "blind_manifest.json", blind_manifest)
    blind_root = root / "blind_packets"
    for generation in generation_records:
        label = labels[generation["generation_id"]]
        capture = capture_by_generation[generation["generation_id"]]
        packet_dir = blind_root / generation["brief_id"] / label
        packet_dir.mkdir(parents=True, exist_ok=True)
        image_entries = []
        for image in capture["images"]:
            source = _resolve_phase_path(root, image["path"])
            if source is None or not source.is_file() or sha256_file(source) != image["sha256"]:
                raise EvaluationError("missing_capture", f"Blind packet image is missing or hash mismatched: {image['image_id']}")
            destination = packet_dir / f'{image["image_id"]}.png'
            shutil.copyfile(source, destination)
            image_entries.append({"image_id": image["image_id"], "state": image["state"],
                                  "path": destination.relative_to(packet_dir).as_posix(),
                                  "sha256": image["sha256"]})
        report_path = _resolve_phase_path(root, capture["neutral_checks"]["path"])
        if report_path is None or not report_path.is_file() or sha256_file(report_path) != capture["neutral_checks"]["sha256"]:
            raise EvaluationError("capture_failed", "Neutral capture report is missing or hash mismatched")
        shutil.copyfile(report_path, packet_dir / "neutral-report.json")
        write_json(packet_dir / "packet.json", {"brief_id": generation["brief_id"], "label": label,
                                                "brief_text": generation["brief_text"], "images": image_entries,
                                                "neutral_report": "neutral-report.json"})
        blind_manifest["packets"][label] = {"packet_sha256": directory_sha256(packet_dir),
                                            "brief_id": generation["brief_id"],
                                            "brief_text_sha256": generation["brief_text_sha256"]}
    generation_by_id = {generation["generation_id"]: generation for generation in generation_records}
    for pair in pairs:
        brief_text = generation_by_id[pair["helix_generation_id"]]["brief_text"]
        for order in ("AB", "BA"):
            first_is_helix = order == "AB"
            first_label = pair["helix_label"] if first_is_helix else pair["rival_label"]
            second_label = pair["rival_label"] if first_is_helix else pair["helix_label"]
            def side(label: str) -> dict[str, str]:
                return {"label": label,
                        "packet_path": (blind_root / pair["brief_id"] / label).relative_to(root).as_posix(),
                        "packet_sha256": blind_manifest["packets"][label]["packet_sha256"]}
            pair_packet_dir = blind_root / "pairs" / pair["pair_id"]
            pair_packet_path = pair_packet_dir / f"{order}.json"
            write_json(pair_packet_path, {"brief_id": pair["brief_id"], "brief_text": brief_text,
                                          "brief_text_sha256": sha256_bytes(brief_text.encode("utf-8")),
                                          "pair_id": pair["pair_id"], "order": order,
                                          "first": side(first_label), "second": side(second_label)})
            blind_manifest["pair_packets"][f"{pair['pair_id']}/{order}"] = sha256_file(pair_packet_path)
    write_json(root / "blind_manifest.json", blind_manifest)
    key = {"schema_version": "1.0", "kind": "sealed_evaluation_key", "phase_id": manifest["phase_id"],
           "label_seed": str(label_seed), "labels": labels, "pairs": pairs, "orders": ["AB", "BA"],
           "blind_manifest_sha256": sha256_file(root / "blind_manifest.json")}
    write_json(key_file, key)
    os.chmod(key_file, 0o600)
    key_hash = sha256_file(key_file)
    state["key_seal"].update({"sealed": True, "key_sha256": key_hash, "sealed_at": utc_now(),
                              "unblinded_at": None, "unblinding_receipt_sha256": None})
    write_json(root / "phase_state.json", state)
    _update_operational_status(root, status="sealed", steps={"sealing": "complete", "generation": "complete", "capture": "complete"})
    return key_hash


def _strict_schema_records(records: Mapping[str, Sequence[tuple[Path, dict[str, Any]]]],
                           manifest: Mapping[str, Any] | None = None) -> None:
    for kind, items in records.items():
        for path, record in items:
            errors = validate_record(record, kind=kind)
            if kind == "judgment":
                errors.extend(_semantic_judgment_errors(record))
            if errors:
                code = {"generation": "generation_failed", "capture": "capture_failed",
                        "judgment": "invalid_judgment", "transfer_trace": "invalid_reference_trace"}.get(kind,
                                           "reference_trace_audit_failed")
                raise EvaluationError(code, f"Invalid {kind} record {path}: {errors[:10]}", evidence_path=str(path))
            if manifest is not None and (record.get("phase") != manifest["phase"]
                                         or record.get("phase_id") != manifest["phase_id"]):
                raise EvaluationError("invalid_scoring_state", f"Record phase differs from manifest: {path}")
            identity = record[ID_FIELDS[kind]]
            duplicates = [other for other_path, other in items if other_path != path and other[ID_FIELDS[kind]] == identity]
            if duplicates:
                raise EvaluationError("invalid_scoring_state", f"Duplicate {kind} ID {identity}")


def _group_metrics(judgments: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, list[Mapping[str, Any]]]]:
    grouped: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
    for record in judgments:
        if record.get("judgment_type") == "metric":
            label = record["metric"]["label"]
            grouped.setdefault(label, {}).setdefault(record["judge_slot"], []).append(record)
    return grouped


def _validate_metric_multiplicity(judgments: Sequence[Mapping[str, Any]], labels: Iterable[str],
                                  manifest: Mapping[str, Any], *,
                                  expected_packets: Mapping[str, str] | None = None,
                                  generation_threads: Iterable[str] = ()) -> dict[str, dict[str, Any]]:
    grouped = _group_metrics(judgments)
    expected_labels = set(labels)
    if set(grouped) != expected_labels:
        raise EvaluationError("missing_metric_judgment", "Metric judgment labels do not exactly match blind outputs")
    aggregates: dict[str, dict[str, Any]] = {}
    judge_model = manifest["models"]["judge"]
    seen_threads: set[str] = set()
    generator_threads = set(generation_threads)
    for record in judgments:
        if (record["judge_model"], record["judge_effort"], record["judge_context_window"]) != (
                judge_model["model"], judge_model["effort"], judge_model["context_window"]):
            raise EvaluationError("generation_model_mismatch", f"Judge config mismatch: {record['judgment_id']}")
        if record["rubric_sha256"] != manifest["rubric"]["sha256"] or record["rubric_version"] != manifest["rubric"]["version"]:
            raise EvaluationError("invalid_judgment", f"Judgment uses a non-frozen rubric: {record['judgment_id']}")
        if record["producer"]["thread_id"] != record["judge_thread_id"]:
            raise EvaluationError("generation_context_not_fresh", f"Judge producer/thread mismatch: {record['judgment_id']}")
        if record["judge_thread_id"] in generator_threads:
            raise EvaluationError("generation_context_not_fresh", f"Generator thread reused as judge: {record['judge_thread_id']}")
        if record["judgment_type"] == "metric" and expected_packets is not None:
            expected_hash = expected_packets.get(record["metric"]["label"])
            if expected_hash is None or record["packet_sha256"] != expected_hash:
                raise EvaluationError("invalid_judgment",
                                      f"Metric packet hash is not the canonical blind packet: {record['judgment_id']}")
        if record["judge_thread_id"] in seen_threads:
            raise EvaluationError("generation_context_not_fresh", f"Judge thread reused: {record['judge_thread_id']}")
        seen_threads.add(record["judge_thread_id"])
    for label in sorted(expected_labels):
        slots = grouped[label]
        if set(slots) - {"J1", "J2", "ADJ"}:
            raise EvaluationError("invalid_judgment", f"Unknown metric slot for {label}")
        base = []
        for slot in ("J1", "J2"):
            if slot not in slots:
                raise EvaluationError("missing_metric_judgment", f"Missing {slot} for {label}")
            base.append(_one_valid_retry(slots[slot], scope=f"{label}/{slot}"))
        adj_records = slots.get("ADJ", [])
        if len(adj_records) > 1:
            raise EvaluationError("adjudication_multiplicity_invalid", f"More than one ADJ for {label}")
        aggregates[label] = aggregate_metric_judgments(base[0], base[1], adj_records[0] if adj_records else None)
    return aggregates


def _validate_pairwise_multiplicity(judgments: Sequence[Mapping[str, Any]],
                                    pairs: Sequence[Mapping[str, Any]], *,
                                    pair_packet_hashes: Mapping[str, str] | None = None) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for record in judgments:
        if record.get("judgment_type") == "pairwise":
            pair = record["pairwise"]
            if pair_packet_hashes is not None:
                expected_hash = pair_packet_hashes.get(f"{pair['pair_id']}/{pair['order']}")
                if expected_hash is None or record["packet_sha256"] != expected_hash:
                    raise EvaluationError("invalid_judgment",
                                          f"Pair packet hash is not canonical for this order: {record['judgment_id']}")
            grouped.setdefault(pair["pair_id"], []).append(record)
    expected = {pair["pair_id"]: pair for pair in pairs}
    if set(grouped) != set(expected):
        raise EvaluationError("missing_pairwise_judgment", "Pairwise judgment IDs do not exactly match sealed pairs")
    verdicts = {}
    for pair_id, pair in expected.items():
        verdicts[pair_id] = resolve_pair_verdict(grouped[pair_id], pair["helix_label"], pair["rival_label"])
    return verdicts


def _frozen_path(phase_dir: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(phase_dir.resolve()).as_posix()
    except ValueError as exc:
        raise EvaluationError("freeze_hash_mismatch", f"Frozen record must be inside the phase: {path}") from exc


def freeze_evidence(phase_dir: str | os.PathLike[str]) -> dict[str, Any]:
    root = Path(phase_dir).resolve()
    manifest = _phase_manifest(root)
    state = _state(root)
    if not state["key_seal"]["sealed"]:
        raise EvaluationError("invalid_scoring_state", "Key must be sealed before evidence freeze")
    if state["evidence_freeze"]["frozen"] or state["key_seal"]["unblinded_at"]:
        raise EvaluationError("freeze_hash_mismatch", "Evidence is already frozen or unblinded")
    records = _load_record_sets(root)
    if records["trace_audit"]:
        raise EvaluationError("invalid_scoring_state", "No audit may exist before evidence freeze and unblinding")
    _strict_schema_records(records, manifest)
    generations = [record for _, record in records["generation"]]
    actual_keys = {(g["participant_id"], g["brief_id"], g["run_index"]) for g in generations}
    if actual_keys != _expected_generation_keys(manifest) or len(generations) != len(actual_keys):
        raise EvaluationError("missing_generation", "Generation count/tuples are incomplete or duplicated")
    if any(g["execution"]["runtime_status"] != "completed" for g in generations):
        raise EvaluationError("generation_failed", "All regular outputs must complete before freeze")
    captures = [record for _, record in records["capture"]]
    if (len(captures) != len(generations)
            or {c["generation_id"] for c in captures} != {g["generation_id"] for g in generations}
            or any(c["status"] != "complete" or c["sanitization"]["residual_scan"] != "pass" for c in captures)):
        raise EvaluationError("missing_capture", "Complete, sanitized captures are required exactly once per generation")
    expected_traces = {g["generation_id"] for g in generations if g["participant_id"] == "helix-design"}
    traces = [record for _, record in records["transfer_trace"]]
    trace_ids = [trace["generation_id"] for trace in traces]
    if set(trace_ids) != expected_traces or len(trace_ids) != len(set(trace_ids)):
        raise EvaluationError("missing_reference_trace", "Every and only HelixDesign generation requires one frozen trace")
    if any(trace["helper_validation"]["status"] != "pass" for trace in traces):
        raise EvaluationError("invalid_reference_trace", "A trace has failed helper validation")
    trace_paths = {trace["generation_id"]: path for path, trace in records["transfer_trace"]}
    for generation in generations:
        if generation["participant_id"] != "helix-design":
            continue
        reference = generation["reference_trace"]
        trace_path = trace_paths.get(generation["generation_id"])
        if (trace_path is None or reference["status"] != "valid"
                or _frozen_path(root, trace_path) != reference["path"]
                or reference["sha256"] != sha256_file(trace_path)):
            raise EvaluationError("invalid_reference_trace",
                                  f"Generation reference_trace link/hash differs from frozen trace: {generation['generation_id']}")
    blind = read_json(root / "blind_manifest.json")
    labels = [label for brief in blind["labels"].values() for label in brief]
    if len(labels) != len(generations) or len(set(labels)) != len(labels):
        raise EvaluationError("invalid_scoring_state", "Blind labels do not match generation counts")
    judgments = [record for _, record in records["judgment"]]
    _validate_metric_multiplicity(
        judgments, labels, manifest,
        expected_packets={label: packet["packet_sha256"] for label, packet in blind["packets"].items()},
        generation_threads=[generation["context"]["thread_id"] for generation in generations])
    _validate_pairwise_multiplicity(judgments, blind["pairs"], pair_packet_hashes=blind["pair_packets"])
    index_entries = []
    kind_order = {kind: index for index, kind in enumerate(("generation", "capture", "transfer_trace", "judgment"))}
    ordered = sorted(((kind, path, record) for kind, items in records.items() if kind != "trace_audit"
                      for path, record in items), key=lambda item: (kind_order[item[0]], item[2][ID_FIELDS[item[0]]]))
    for kind, path, record in ordered:
        index_entries.append({"record_kind": kind, "record_id": record[ID_FIELDS[kind]],
                              "path": _frozen_path(root, path), "sha256": sha256_file(path)})
    freeze_index = {"schema_version": "1.0", "kind": "freeze_index", "phase": manifest["phase"],
                    "phase_id": manifest["phase_id"], "frozen_at": utc_now(), "entries": index_entries}
    errors = validate_record(freeze_index, kind="freeze_index")
    if errors:
        raise EvaluationError("freeze_hash_mismatch", f"Internal freeze index invalid: {errors}")
    write_json(root / "freeze_index.json", freeze_index)
    index_hash = sha256_file(root / "freeze_index.json")
    state["evidence_freeze"].update({"frozen": True, "freeze_index_path": "freeze_index.json",
                                     "freeze_index_sha256": index_hash, "frozen_at": freeze_index["frozen_at"]})
    write_json(root / "phase_state.json", state)
    _update_operational_status(root, status="evidence_frozen",
                               steps={"judging": "complete", "evidence_freeze": "complete"})
    return freeze_index


def verify_frozen_hashes(phase_dir: str | os.PathLike[str]) -> list[dict[str, Any]]:
    root = Path(phase_dir).resolve()
    blockers: list[dict[str, Any]] = []
    try:
        state = _state(root)
    except (OSError, ValueError, EvaluationError) as exc:
        return [EvaluationError("freeze_hash_mismatch", f"Cannot read phase state: {exc}").blocker()]
    frozen = state["evidence_freeze"]
    if not frozen["frozen"]:
        return [EvaluationError("evidence_not_frozen_before_unblinding", "Evidence is not frozen").blocker()]
    index_path = _resolve_phase_path(root, frozen["freeze_index_path"])
    if index_path is None or not index_path.is_file():
        return [EvaluationError("freeze_hash_mismatch", "Freeze index is missing").blocker()]
    if sha256_file(index_path) != frozen["freeze_index_sha256"]:
        return [EvaluationError("freeze_hash_mismatch", "Freeze index hash differs from phase_state").blocker()]
    index = read_json(index_path)
    errors = validate_record(index, kind="freeze_index")
    if errors:
        return [EvaluationError("freeze_hash_mismatch", f"Freeze index schema invalid: {errors[:4]}").blocker()]
    seen: set[tuple[str, str]] = set()
    frozen_files: set[Path] = set()
    for entry in index["entries"]:
        identity = (entry["record_kind"], entry["record_id"])
        if identity in seen:
            blockers.append(EvaluationError("freeze_hash_mismatch", f"Duplicate freeze entry {identity}").blocker())
        seen.add(identity)
        record_path = _resolve_phase_path(root, entry["path"])
        if record_path is None or not record_path.is_file() or not record_path.resolve().is_relative_to(root):
            blockers.append(EvaluationError("freeze_hash_mismatch", f"Frozen record is missing/outside phase: {entry['path']}").blocker())
            continue
        frozen_files.add(record_path.resolve())
        if sha256_file(record_path) != entry["sha256"]:
            blockers.append(EvaluationError("freeze_hash_mismatch", f"Frozen hash changed: {entry['path']}", evidence_path=entry["path"]).blocker())
    try:
        current = _load_record_sets(root)
        for kind, items in current.items():
            if kind == "trace_audit":
                continue
            for path, _ in items:
                if path.resolve() not in frozen_files:
                    blockers.append(EvaluationError("freeze_hash_mismatch", f"Unfrozen record appeared after freeze: {path}").blocker())
    except (OSError, ValueError, EvaluationError) as exc:
        blockers.append(EvaluationError("freeze_hash_mismatch", f"Cannot reconcile current records to freeze index: {exc}").blocker())
    return blockers


def unblind(phase_dir: str | os.PathLike[str], key_path: str | os.PathLike[str]) -> dict[str, Any]:
    root = Path(phase_dir).resolve()
    state = _state(root)
    if state["key_seal"]["unblinded_at"]:
        raise EvaluationError("invalid_scoring_state", "Phase is already unblinded")
    if not state["key_seal"]["sealed"]:
        raise EvaluationError("invalid_scoring_state", "Key was never sealed")
    if not state["evidence_freeze"]["frozen"]:
        raise EvaluationError("evidence_not_frozen_before_unblinding", "Evidence freeze must complete before unblinding")
    hash_errors = verify_frozen_hashes(root)
    if hash_errors:
        raise EvaluationError("freeze_hash_mismatch", "Refusing unblinding: " + hash_errors[0]["message"])
    key_file = Path(key_path)
    if not key_file.is_file() or sha256_file(key_file) != state["key_seal"]["key_sha256"]:
        raise EvaluationError("key_hash_mismatch", "Sealed key hash does not match phase_state")
    # Opening/parsing the key is deliberately after every frozen hash verification.
    key = read_json(key_file)
    if key.get("phase_id") != state["phase_id"] or key.get("kind") != "sealed_evaluation_key":
        raise EvaluationError("key_hash_mismatch", "Key phase/kind does not match phase state")
    if key.get("blind_manifest_sha256") != sha256_file(root / "blind_manifest.json"):
        raise EvaluationError("key_hash_mismatch", "Blind manifest changed after key sealing")
    records = _load_record_sets(root)
    if records["trace_audit"]:
        raise EvaluationError("invalid_scoring_state", "Pre-existing audit records invalidate the unblinding sequence")
    expected_ids = {record["generation_id"] for _, record in records["generation"]}
    if set(key.get("labels", {})) != expected_ids:
        raise EvaluationError("key_hash_mismatch", "Key labels do not match frozen generation IDs")
    expected_pairs = (len(_phase_manifest(root)["expected_counts"]["briefs"])
                      * len(_phase_manifest(root)["included_rivals"])
                      * _phase_manifest(root)["expected_counts"]["runs_per_brief"])
    if len(key.get("pairs", [])) != expected_pairs:
        raise EvaluationError("key_hash_mismatch", "Key pair count does not match the frozen manifest")
    blind_manifest = read_json(root / "blind_manifest.json")
    published = {"schema_version": "1.0", "kind": "unblinded_mapping", "phase_id": state["phase_id"],
                 "published_at": utc_now(), "key_sha256": state["key_seal"]["key_sha256"],
                 "blind_manifest_sha256": key["blind_manifest_sha256"],
                 "labels": key["labels"], "pairs": key["pairs"],
                 "packets": blind_manifest["packets"], "pair_packets": blind_manifest["pair_packets"]}
    write_json(root / "unblinded.json", published)
    receipt = {"schema_version": "1.0", "kind": "unblinding_receipt", "phase_id": state["phase_id"],
               "published_at": published["published_at"],
               "key_path": str(key_file.resolve()), "key_sha256": state["key_seal"]["key_sha256"],
               "blind_manifest_sha256": key["blind_manifest_sha256"],
               "unblinded_sha256": sha256_file(root / "unblinded.json")}
    write_json(root / "unblinding-receipt.json", receipt)
    state["key_seal"].update({"unblinded_at": published["published_at"],
                              "unblinding_receipt_sha256": sha256_file(root / "unblinding-receipt.json")})
    write_json(root / "phase_state.json", state)
    _update_operational_status(root, status="unblinded", steps={"unblinding": "complete"})
    return published


def record_trace_audit(audit: Mapping[str, Any], freeze_index: Mapping[str, Any],
                       phase_dir: str | os.PathLike[str] | None = None, *,
                       audit_path: str | os.PathLike[str] | None = None) -> bool:
    errors = validate_record(audit, kind="trace_audit")
    if errors:
        raise EvaluationError("reference_trace_audit_failed", f"Invalid audit schema: {errors[:8]}")
    if phase_dir is not None and not _state(phase_dir)["key_seal"]["unblinded_at"]:
        raise EvaluationError("invalid_scoring_state", "Trace audits must occur after unblinding")
    matching = [entry for entry in freeze_index["entries"]
                if entry["record_kind"] == "transfer_trace" and entry["record_id"] == audit["trace_id"]]
    if len(matching) != 1:
        raise EvaluationError("missing_reference_trace", f"Trace is absent from freeze index: {audit['trace_id']}")
    if audit["trace_sha256"] != matching[0]["sha256"]:
        raise EvaluationError("freeze_hash_mismatch", f"Audit trace hash differs from frozen trace: {audit['trace_id']}")
    if phase_dir is not None:
        root = Path(phase_dir).resolve()
        trace = read_json(root / matching[0]["path"])
        if (audit["generation_id"] != trace["generation_id"] or audit["brief_id"] != trace["brief_id"]
                or audit["trace_id"] != trace["trace_id"]):
            raise EvaluationError("reference_trace_audit_failed", "Audit trace/generation/brief identity is inconsistent")
        marker = root / "unblinded.json"
        if audit_path is None:
            candidates = [path for path, candidate in _load_record_sets(root)["trace_audit"]
                          if candidate.get("audit_id") == audit["audit_id"]]
            if len(candidates) != 1:
                raise EvaluationError("invalid_scoring_state", "Audit ID must resolve to exactly one actual audit file")
            actual_path = candidates[0].resolve()
        else:
            actual_path = Path(audit_path).resolve()
        canonical_path = (root / "audits" / f"{audit['audit_id']}.json").resolve()
        if actual_path != canonical_path or not actual_path.is_file():
            raise EvaluationError("invalid_scoring_state",
                                  "Audit filename/location must canonically match audit_id; renamed files are invalid",
                                  evidence_path=str(actual_path))
        if read_json(actual_path) != audit:
            raise EvaluationError("reference_trace_audit_failed", "Audit object differs from its actual audit file")
        if not marker.is_file():
            raise EvaluationError("invalid_scoring_state", "The actual unblinding marker is missing")
        if actual_path.stat().st_mtime_ns < marker.stat().st_mtime_ns:
            raise EvaluationError("invalid_scoring_state", "Actual audit file predates the real unblinding marker")
    return True


def verify_unblinding_mapping(phase_dir: str | os.PathLike[str], state: Mapping[str, Any],
                              mapping: Mapping[str, Any]) -> list[str]:
    """Verify current mapping/blind packets against the external sealed key and receipt."""
    root = Path(phase_dir).resolve()
    receipt_path = root / "unblinding-receipt.json"
    if not receipt_path.is_file():
        return ["unblinding receipt is missing"]
    try:
        receipt = read_json(receipt_path)
        expected_mapping_fields = {
            "schema_version": "1.0", "kind": "unblinded_mapping", "phase_id": state["phase_id"],
            "published_at": state["key_seal"]["unblinded_at"],
            "key_sha256": state["key_seal"]["key_sha256"],
            "blind_manifest_sha256": sha256_file(root / "blind_manifest.json"),
        }
        if any(mapping.get(name) != value for name, value in expected_mapping_fields.items()):
            return ["published mapping phase/time/key/blind-manifest fields differ from operational phase state"]
        if (receipt.get("schema_version") != "1.0" or receipt.get("kind") != "unblinding_receipt"
                or receipt.get("phase_id") != state["phase_id"]
                or receipt.get("published_at") != mapping.get("published_at")
                or receipt.get("key_sha256") != state["key_seal"]["key_sha256"]
                or receipt.get("blind_manifest_sha256") != mapping.get("blind_manifest_sha256")
                or receipt.get("unblinded_sha256") != sha256_file(root / "unblinded.json")
                or state["key_seal"].get("unblinding_receipt_sha256") != sha256_file(receipt_path)):
            return ["unblinding receipt hash/fields or operational receipt anchor differs"]
        key_path = Path(receipt["key_path"])
        if key_path.resolve().is_relative_to(root) or not key_path.is_file() or sha256_file(key_path) != state["key_seal"]["key_sha256"]:
            return ["external sealed key path/hash does not verify"]
        key = read_json(key_path)
        if key.get("blind_manifest_sha256") != receipt["blind_manifest_sha256"]:
            return ["sealed key does not match current blind-manifest receipt"]
        if mapping.get("labels") != key.get("labels") or mapping.get("pairs") != key.get("pairs"):
            return ["published participant mapping differs from the sealed key"]
        blind = read_json(root / "blind_manifest.json")
        if mapping.get("packets") != blind.get("packets") or mapping.get("pair_packets") != blind.get("pair_packets"):
            return ["published canonical packet hashes differ from blind manifest"]
        generations = [record for _, record in _load_record_sets(root)["generation"]]
        expected_labels: dict[str, list[str]] = {}
        for generation in generations:
            expected_labels.setdefault(generation["brief_id"], []).append(key["labels"][generation["generation_id"]])
        for labels in expected_labels.values():
            labels.sort()
        actual_labels = {brief: sorted(labels) for brief, labels in blind["labels"].items()}
        if actual_labels != expected_labels:
            return ["blind labels differ from sealed generation/brief mapping"]
        expected_public_pairs = [{field: pair[field] for field in ("pair_id", "brief_id", "helix_label", "rival_label")}
                                 for pair in key["pairs"]]
        if blind["pairs"] != expected_public_pairs:
            return ["blind pairs differ from the sealed pair mapping"]
        for label, packet in blind["packets"].items():
            packet_dir = root / "blind_packets" / packet["brief_id"] / label
            if not packet_dir.is_dir() or directory_sha256(packet_dir) != packet["packet_sha256"]:
                return [f"canonical metric packet hash drifted for {label}"]
        for key_name, expected_hash in blind["pair_packets"].items():
            pair_id, order = key_name.rsplit("/", 1)
            path = root / "blind_packets" / "pairs" / pair_id / f"{order}.json"
            if not path.is_file() or sha256_file(path) != expected_hash:
                return [f"canonical pair packet hash drifted for {key_name}"]
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        return [f"Cannot verify unblinding receipt/packets: {exc}"]
    return []


def _add_blocker(blockers: list[dict[str, Any]], code: str, message: str, scope: str,
                 evidence_path: str | None = None) -> None:
    item = {"code": code, "message": message, "scope": scope, "evidence_path": evidence_path}
    if item not in blockers:
        blockers.append(item)


def _valid_phase_records(records: Mapping[str, Sequence[tuple[Path, dict[str, Any]]]],
                         manifest: Mapping[str, Any],
                         blockers: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    valid: dict[str, list[dict[str, Any]]] = {}
    code_for_kind = {"generation": "generation_failed", "capture": "capture_failed",
                     "judgment": "invalid_judgment", "transfer_trace": "invalid_reference_trace",
                     "trace_audit": "reference_trace_audit_failed"}
    for kind, items in records.items():
        valid[kind] = []
        seen: set[str] = set()
        for path, record in items:
            errors = validate_record(record, kind=kind)
            if kind == "judgment":
                errors.extend(_semantic_judgment_errors(record))
            if record.get("phase") != manifest["phase"] or record.get("phase_id") != manifest["phase_id"]:
                errors.append("record phase/phase_id differs from frozen manifest")
            identity = record.get(ID_FIELDS[kind], str(path))
            if identity in seen:
                errors.append("duplicate record ID")
            seen.add(identity)
            if errors:
                _add_blocker(blockers, code_for_kind[kind], f"Invalid {kind}: {errors[:8]}", identity, str(path))
            else:
                valid[kind].append(record)
    return valid


def _verify_generation_semantics(generations: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any],
                                 blockers: list[dict[str, Any]]) -> None:
    actual = [(g["participant_id"], g["brief_id"], g["run_index"]) for g in generations]
    expected = _expected_generation_keys(manifest)
    if len(actual) != len(set(actual)):
        _add_blocker(blockers, "missing_generation", "Duplicate participant/brief/run generation tuple", "generations")
    for key in sorted(set(actual) - expected):
        _add_blocker(blockers, "missing_generation",
                     f"Generation outside frozen count or designation: {key}", str(key))
    for key in sorted(expected - set(actual)):
        _add_blocker(blockers, "missing_generation", f"Required generation tuple is missing: {key}", str(key))
    try:
        frozen_briefs = frozen_brief_texts(manifest)
    except EvaluationError as exc:
        _add_blocker(blockers, exc.code, exc.message, "briefs")
        frozen_briefs = {}
    participants = {item["participant_id"]: item for item in manifest["participants"]}
    model = manifest["models"]["generation"]
    threads: set[str] = set()
    for generation in generations:
        generation_id = generation["generation_id"]
        execution = generation["execution"]
        if execution["runtime_status"] != "completed":
            _add_blocker(blockers, "generation_failed", f"Generation runtime is {execution['runtime_status']}", generation_id)
        thread = generation["context"]["thread_id"]
        if thread in threads or generation["producer"]["thread_id"] != thread:
            _add_blocker(blockers, "generation_context_not_fresh", "Generation thread is reused or producer mismatched", generation_id)
        threads.add(thread)
        if ((execution["model"], execution["effort"], execution["context_window"])
                != (model["model"], model["effort"], model["context_window"])):
            _add_blocker(blockers, "generation_model_mismatch", "Observed model/effort/context differs from frozen manifest", generation_id)
        frozen_text = frozen_briefs.get(generation["brief_id"])
        if (sha256_bytes(generation["brief_text"].encode("utf-8")) != generation["brief_text_sha256"]
                or frozen_text is None or generation["brief_text"] != frozen_text
                or generation["brief_text_sha256"] != sha256_bytes(frozen_text.encode("utf-8"))):
            _add_blocker(blockers, "generation_input_leakage",
                         "Brief text/hash is not the verbatim section in the hash-verified frozen briefs file", generation_id)
        answers = manifest.get("clarification_answers", {}).get(generation["brief_id"], [])
        if (execution["clarification_answers"] != answers
                or execution["clarification_answers_sha256"] != sha256_json(answers)):
            _add_blocker(blockers, "generation_input_leakage", "Clarification answers differ from frozen uniform answers", generation_id)
        participant = participants.get(generation["participant_id"], {})
        skill = generation["skill"]
        if (not participant or skill["name"] != participant.get("skill_name")
                or any(skill[field] != participant.get(field) for field in
                       ("source", "version", "source_revision", "package_sha256", "evals_excluded"))):
            _add_blocker(blockers, "skill_package_leakage", "Skill package is not the frozen participant package", generation_id)
        required_trace = generation["participant_id"] == "helix-design"
        if generation["reference_trace"]["required"] != required_trace:
            _add_blocker(blockers, "invalid_reference_trace", "Reference trace required flag differs from participant role", generation_id)


def _verify_capture_semantics(captures: Sequence[Mapping[str, Any]], generations: Sequence[Mapping[str, Any]],
                              phase_dir: Path, blockers: list[dict[str, Any]]) -> None:
    expected = {generation["generation_id"]: generation for generation in generations}
    seen: set[str] = set()
    for capture in captures:
        generation_id = capture["generation_id"]
        if generation_id not in expected or generation_id in seen:
            _add_blocker(blockers, "capture_failed", "Capture missing generation or duplicated generation capture", capture["capture_id"])
            continue
        seen.add(generation_id)
        if capture["brief_id"] != expected[generation_id]["brief_id"]:
            _add_blocker(blockers, "capture_failed", "Capture brief differs from its generation", capture["capture_id"])
        if capture["status"] == "unavailable":
            code = "capture_unavailable"
        elif capture["status"] != "complete":
            code = "capture_failed"
        else:
            code = None
        if code:
            _add_blocker(blockers, code, f"Capture status is {capture['status']}: {capture['limitations']}", generation_id)
        if capture["sanitization"]["residual_scan"] != "pass" or capture["sanitization"]["residual_matches"]:
            _add_blocker(blockers, "sanitization_failed", "Residual blind identifiers remain after sanitization", generation_id)
        required = {spec["image_id"] for spec in required_states_for_brief(capture["brief_id"])}
        images = {image["image_id"]: image for image in capture["images"]}
        if set(images) != required or len(images) != len(capture["images"]) or any(
                image["status"] != "captured" or not image["path"] or not image["sha256"] for image in capture["images"]):
            _add_blocker(blockers, "missing_capture", f"Required image states are incomplete: {sorted(required)}", generation_id)
        for image in capture["images"]:
            image_path = _resolve_phase_path(phase_dir, image["path"]) if image["path"] else None
            if image["status"] == "captured" and (image_path is None or not image_path.is_file()
                                                   or sha256_file(image_path) != image["sha256"]):
                _add_blocker(blockers, "capture_failed", f"Capture image failed current hash verification: {image['image_id']}", generation_id)
        report_path = _resolve_phase_path(phase_dir, capture["neutral_checks"]["path"])
        if (report_path is None or not report_path.is_file()
                or sha256_file(report_path) != capture["neutral_checks"]["sha256"]):
            _add_blocker(blockers, "capture_failed", "Neutral report failed current hash verification", generation_id)
        unverified = [item["item_id"] for item in capture["neutral_checks"]["floor_items"] if item["status"] == "unverified"]
        if unverified:
            _add_blocker(blockers, "unverified_floor_check", f"Mandatory neutral checks unverified: {unverified}", generation_id)
    for generation_id in sorted(set(expected) - seen):
        _add_blocker(blockers, "missing_capture", "Generation has no valid capture record", generation_id)


def _verify_trace_semantics(traces: Sequence[Mapping[str, Any]], generations: Sequence[Mapping[str, Any]],
                            blockers: list[dict[str, Any]]) -> None:
    expected = {g["generation_id"] for g in generations if g["participant_id"] == "helix-design"}
    seen: set[str] = set()
    known = {g["generation_id"]: g for g in generations}
    for trace in traces:
        generation_id = trace["generation_id"]
        if generation_id not in expected or generation_id in seen:
            _add_blocker(blockers, "invalid_reference_trace", "Trace belongs to a rival, unknown generation or duplicate", trace["trace_id"])
            continue
        seen.add(generation_id)
        if generation_id in known and trace["brief_id"] != known[generation_id]["brief_id"]:
            _add_blocker(blockers, "invalid_reference_trace", "Trace brief differs from its generation", trace["trace_id"])
        if trace["helper_validation"]["status"] != "pass" or trace["helper_validation"]["errors"]:
            _add_blocker(blockers, "invalid_reference_trace", "Trace helper validation did not pass", generation_id)
        generation = known.get(generation_id)
        if generation:
            generation_network = generation["execution"]["network"]
            if trace["network"]["mode"] != generation_network["mode"]:
                code = "offline_run_failed" if "disabled" in {trace["network"]["mode"], generation_network["mode"]} else "invalid_reference_trace"
                _add_blocker(blockers, code, "Trace network mode conflicts with generation", generation_id)
            if generation_network["mode"] == "disabled" and trace["network"]["live_web_used"]:
                _add_blocker(blockers, "offline_run_failed", "Disabled trace claims live web use", generation_id)
            if trace["network"]["mode"] == "disabled" and (
                    not trace["network"]["bundled_references_used"] or trace["network"]["live_web_used"]
                    or not trace["routing"]["bundled_references_only"]):
                _add_blocker(blockers, "offline_run_failed", "Offline trace is not bundled-only with live web false", generation_id)
    for generation_id in sorted(expected - seen):
        _add_blocker(blockers, "missing_reference_trace", "HelixDesign generation lacks a valid frozen trace", generation_id)


def probe_run_binding(manifest: Mapping[str, Any], generation: Mapping[str, Any]) -> dict[str, Any]:
    return {"phase_id": manifest["phase_id"], "generation_id": generation["generation_id"],
            "participant_id": generation["participant_id"], "brief_id": generation["brief_id"],
            "run_index": generation["run_index"], "generation_thread_id": generation["context"]["thread_id"],
            "prompt_sha256": generation["context"]["prompt_sha256"],
            "package_sha256": generation["skill"]["package_sha256"],
            "output_sha256": generation["output"]["sha256"] if generation.get("output") else None,
            "network_mode": "disabled"}


def structured_probe(artifact: Mapping[str, Any] | None, expected_kind: str,
                     manifest: Mapping[str, Any], generation: Mapping[str, Any],
                     phase_dir: Path) -> tuple[dict[str, Any] | None, Path | None, list[str]]:
    """Load and bind real probe claims; a generic name/hash is never sufficient."""
    if not artifact:
        return None, None, ["missing probe artifact"]
    raw_path = Path(artifact["path"])
    candidates = [raw_path] if raw_path.is_absolute() else [phase_dir / raw_path, Path.cwd() / raw_path, REPO_ROOT / raw_path]
    path = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)
    if path is None or sha256_file(path) != artifact["sha256"]:
        return None, path, ["probe path/hash does not verify"]
    if artifact.get("bytes") is not None and artifact["bytes"] != path.stat().st_size:
        return None, path, ["probe byte count does not match artifact descriptor"]
    if path.stat().st_size > 1024 * 1024:
        return None, path, ["probe exceeds the 1 MiB structured-evidence limit"]
    try:
        record = read_json(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return None, path, [f"probe is not valid JSON: {exc}"]
    errors: list[str] = []
    if not isinstance(record, dict):
        return None, path, ["probe root must be an object"]
    errors.extend(validate_record(record, kind=expected_kind))
    binding = record.get("run")
    expected_binding = probe_run_binding(manifest, generation)
    if binding != expected_binding:
        errors.append("probe run binding differs from phase/generation/thread/prompt/package/output/network")
    if record.get("run_sha256") != sha256_json(expected_binding):
        errors.append("probe run_sha256 does not bind the canonical run identity")
    environment = record.get("environment")
    mechanism = generation["execution"]["network"]["mechanism"]
    if not isinstance(mechanism, str) or mechanism not in OFFLINE_ENFORCEMENT_MECHANISMS:
        errors.append("generation network mechanism is not an allowlisted concrete sandbox")
    if not isinstance(environment, dict) or environment.get("mechanism") != mechanism:
        errors.append("probe environment mechanism differs from the designated generation")
    if record.get("environment_sha256") != sha256_json(environment):
        errors.append("probe environment_sha256 is invalid")
    results = record.get("results")
    if not isinstance(results, dict):
        results = {}
    if expected_kind == "offline_egress_probe":
        required = {"outbound_model_tool_egress": "denied", "web_search": "denied", "web_fetch": "denied"}
    else:
        required = {"thread_spawn_result": "available", "tool_transport": "available"}
    for name, outcome in required.items():
        result = results.get(name)
        evidence = result.get("evidence") if isinstance(result, dict) else None
        content = evidence.get("content") if isinstance(evidence, dict) else None
        if (not isinstance(result, dict) or result.get("attempted") is not True
                or result.get("outcome") != outcome
                or not isinstance(evidence, dict) or evidence.get("type") != "text"
                or not isinstance(content, str) or not content.strip()):
            errors.append(f"{name} requires a true attempt, outcome={outcome}, and typed nonempty text evidence")
    return record, path, errors


def _verify_offline(generations: Sequence[Mapping[str, Any]], traces: Sequence[Mapping[str, Any]],
                    audits: Sequence[Mapping[str, Any]], manifest: Mapping[str, Any], phase_dir: Path,
                    blockers: list[dict[str, Any]]) -> int:
    designated = [g for g in generations if _designated(manifest, g)]
    for generation in generations:
        mode = generation["execution"]["network"]["mode"]
        is_designated = _designated(manifest, generation)
        if (mode == "disabled" or generation["offline_bundled_run"]) and not is_designated:
            _add_blocker(blockers, "network_disabled_violation",
                         "Only the exact designated regular HelixDesign run may be disabled/offline; probes cannot waive this",
                         generation["generation_id"])
        if not is_designated and mode != "enabled" and mode != "disabled":
            _add_blocker(blockers, "generation_failed", "Ordinary generation network mode must be enabled", generation["generation_id"])
    passed = 0
    if len(designated) != 1:
        _add_blocker(blockers, "offline_run_missing", "Exactly one designated regular HelixDesign generation is required", "offline_designation")
    for generation in designated:
        generation_id = generation["generation_id"]
        network = generation["execution"]["network"]
        mode = network["mode"]
        if mode == "blocked_environment":
            _add_blocker(blockers, "blocked_environment", network["blocked_reason"] or "No verified River-preserving offline sandbox", generation_id)
        elif mode != "disabled":
            _add_blocker(blockers, "offline_run_missing", "Designated run did not execute under real disabled-network enforcement", generation_id)
        else:
            if not generation["offline_bundled_run"] or not network["bundled_references_only"]:
                _add_blocker(blockers, "offline_run_failed", "Designated generation is not marked bundled-only", generation_id)
            mechanism = network["mechanism"]
            enforcement_ok = isinstance(mechanism, str) and mechanism in OFFLINE_ENFORCEMENT_MECHANISMS
            egress_probe, egress_path, egress_errors = structured_probe(
                network["probe"], "offline_egress_probe", manifest, generation, phase_dir)
            control_probe, control_path, control_errors = structured_probe(
                network["control_plane_probe"], "river_control_plane_probe", manifest, generation, phase_dir)
            if egress_probe and control_probe and egress_probe.get("environment") != control_probe.get("environment"):
                control_errors.append("egress and control-plane probes disagree about the sandbox environment")
            if egress_path is not None and control_path is not None and egress_path == control_path:
                control_errors.append("egress and control-plane evidence must be separate probe artifacts")
            if not enforcement_ok or egress_errors or control_errors or generation.get("output") is None:
                _add_blocker(blockers, "blocked_environment",
                             "Designated run lacks structured, run/environment-bound real enforcement and River control-plane evidence: "
                             + "; ".join(egress_errors + control_errors + (["missing output hash"] if generation.get("output") is None else [])),
                             generation_id)
            if generation["execution"]["runtime_status"] != "completed":
                _add_blocker(blockers, "offline_run_failed", "Designated offline generation failed", generation_id)
            matching_traces = [trace for trace in traces if trace["generation_id"] == generation_id]
            matching_audits = [audit for audit in audits if audit["generation_id"] == generation_id]
            if not matching_traces or not matching_audits:
                _add_blocker(blockers, "offline_run_failed", "Designated offline trace/audit is incomplete", generation_id)
            elif all(trace["network"]["mode"] == "disabled" and trace["network"]["bundled_references_used"]
                     and not trace["network"]["live_web_used"] and trace["network"]["probe"] == network["probe"]
                     for trace in matching_traces) and all(
                         audit["status"] == "pass" and audit["checks"]["offline_bundled_only"] == "pass"
                         for audit in matching_audits):
                passed = 1
            else:
                _add_blocker(blockers, "offline_run_failed", "Offline trace or audit does not prove bundled-only execution", generation_id)
    try:
        status = read_json(phase_dir / "run_status.json")
        if status.get("steps", {}).get("offline_run") == "blocked_environment" or any(
                blocker.get("code") == "blocked_environment" for blocker in status.get("blockers", [])):
            _add_blocker(blockers, "blocked_environment", "Run status records unavailable real offline enforcement", "offline_run")
    except OSError:
        pass
    if any(item["code"] in {"blocked_environment", "offline_run_failed", "offline_run_missing",
                            "network_disabled_violation", "offline_designation_invalid"} for item in blockers):
        passed = 0
    return passed


def _verify_audits(audits: Sequence[Mapping[str, Any]], traces: Sequence[Mapping[str, Any]],
                   generations: Sequence[Mapping[str, Any]], judgments: Sequence[Mapping[str, Any]],
                   manifest: Mapping[str, Any], phase_dir: Path,
                   freeze_index: Mapping[str, Any], blockers: list[dict[str, Any]], *,
                   audit_paths: Mapping[str, Path] | None = None) -> int:
    expected = {g["generation_id"]: g for g in generations if g["participant_id"] == "helix-design"}
    seen: set[str] = set()
    judge_threads = {record["judge_thread_id"] for record in judgments}
    auditor_threads: set[str] = set()
    generation_threads = {record["context"]["thread_id"] for record in generations}
    model = manifest["models"]["judge"]
    passed = 0
    for audit in audits:
        generation_id = audit["generation_id"]
        if generation_id not in expected or generation_id in seen:
            _add_blocker(blockers, "missing_audit", "Audit missing/duplicated for a HelixDesign generation", audit["audit_id"])
            continue
        seen.add(generation_id)
        try:
            record_trace_audit(audit, freeze_index, phase_dir,
                               audit_path=(audit_paths or {}).get(audit["audit_id"]))
        except EvaluationError as exc:
            _add_blocker(blockers, exc.code, exc.message, audit["audit_id"])
            continue
        if (audit["auditor_thread_id"] in judge_threads or audit["auditor_thread_id"] in generation_threads
                or audit["auditor_thread_id"] in auditor_threads
                or audit["producer"]["thread_id"] != audit["auditor_thread_id"]):
            _add_blocker(blockers, "reference_trace_audit_failed", "Auditor is reused or not independent of generator/judge", audit["audit_id"])
        auditor_threads.add(audit["auditor_thread_id"])
        if (audit["auditor_model"], audit["auditor_effort"], audit["auditor_context_window"]) != (
                model["model"], model["effort"], model["context_window"]):
            _add_blocker(blockers, "generation_model_mismatch", "Auditor model config differs from fixed judge config", audit["audit_id"])
        checks = list(audit["checks"].values())
        offline = _designated(manifest, expected[generation_id])
        checks_valid = all(value == "pass" for name, value in audit["checks"].items()
                           if name != "offline_bundled_only" or offline)
        if not offline and audit["checks"]["offline_bundled_only"] not in {"pass", "not_applicable"}:
            checks_valid = False
        if audit["status"] == "pass" and checks_valid:
            passed += 1
        else:
            _add_blocker(blockers, "reference_trace_audit_failed", f"Trace audit failed checks: {checks}", generation_id)
    for generation_id in sorted(set(expected) - seen):
        _add_blocker(blockers, "missing_audit", "HelixDesign trace has no independent post-unblinding audit", generation_id)
    return passed


def _actual_counts(records: Mapping[str, Sequence[Mapping[str, Any]]], offline_runs_passed: int) -> dict[str, Any]:
    judgments = records["judgment"]
    return {"outputs_completed": sum(g["execution"]["runtime_status"] == "completed" for g in records["generation"]),
            "capture_records_complete": sum(c["status"] == "complete" for c in records["capture"]),
            "base_metric_judgments_valid": sum(j["status"] == "valid" and j["judgment_type"] == "metric"
                                                and j["judge_slot"] in {"J1", "J2"} for j in judgments),
            "actual_adjudications": sum(j["status"] == "valid" and j["judgment_type"] == "metric"
                                         and j["judge_slot"] == "ADJ" for j in judgments),
            "pairwise_judgments_valid": sum(j["status"] == "valid" and j["judgment_type"] == "pairwise" for j in judgments),
            "traces_valid": sum(t["helper_validation"]["status"] == "pass" for t in records["transfer_trace"]),
            "audits_passed": sum(a["status"] == "pass" for a in records["trace_audit"]),
            "offline_runs_passed": offline_runs_passed, "missing": [], "invalid": []}


def validate_phase_report(phase_dir: str | os.PathLike[str], mode: str,
                          tasks_path: str | os.PathLike[str] | None = None,
                          pilot_corrections_path: str | os.PathLike[str] | None = None,
                          final_matrix_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    root = Path(phase_dir).resolve()
    manifest = _phase_manifest(root)
    frozen_input_errors = verify_frozen_input_hashes(manifest)
    if mode not in {"pilot", "final"} or mode != manifest["phase"]:
        raise EvaluationError("invalid_scoring_state", "Validation mode must match the frozen phase")
    blockers: list[dict[str, Any]] = []
    for error in frozen_input_errors:
        _add_blocker(blockers, "freeze_hash_mismatch", f"Frozen input drift: {error}", "frozen_inputs")
    state = _state(root)
    if not state["key_seal"]["sealed"]:
        _add_blocker(blockers, "invalid_scoring_state", "Key was not sealed before validation", "key_seal")
    if not state["key_seal"]["unblinded_at"]:
        _add_blocker(blockers, "invalid_scoring_state", "Validation requires completed unblinding", "key_seal")
    unblinded_path = root / "unblinded.json"
    if not unblinded_path.is_file():
        _add_blocker(blockers, "invalid_scoring_state", "Unblinded mapping is missing", "unblinded")
        unblinded = {"labels": {}, "pairs": []}
    else:
        unblinded = read_json(unblinded_path)
        for error in verify_unblinding_mapping(root, state, unblinded):
            _add_blocker(blockers, "freeze_hash_mismatch", error, "unblinded")
    blockers.extend(verify_frozen_hashes(root))
    index_path = _resolve_phase_path(root, state["evidence_freeze"]["freeze_index_path"])
    freeze_index = read_json(index_path) if index_path and index_path.is_file() else {"entries": []}
    try:
        raw_records = _load_record_sets(root)
    except (OSError, ValueError, EvaluationError) as exc:
        _add_blocker(blockers, "freeze_hash_mismatch", f"Cannot read all phase records: {exc}", "records")
        raw_records = {kind: [] for kind in RECORD_DIRS}
    records = _valid_phase_records(raw_records, manifest, blockers)
    _verify_generation_semantics(records["generation"], manifest, blockers)
    _verify_capture_semantics(records["capture"], records["generation"], root, blockers)
    _verify_trace_semantics(records["transfer_trace"], records["generation"], blockers)
    labels = [record["generation_id"] for record in records["generation"]]
    label_map = unblinded.get("labels", {})
    if set(label_map) != set(labels):
        _add_blocker(blockers, "freeze_hash_mismatch", "Unblinded mapping does not match frozen generations", "unblinded")
    aggregates: dict[str, dict[str, Any]] = {}
    pair_verdicts: dict[str, dict[str, Any]] = {}
    try:
        aggregates = _validate_metric_multiplicity(
            records["judgment"], label_map.values(), manifest,
            expected_packets={label: packet["packet_sha256"] for label, packet in unblinded.get("packets", {}).items()},
            generation_threads=[generation["context"]["thread_id"] for generation in records["generation"]])
    except EvaluationError as exc:
        _add_blocker(blockers, exc.code, exc.message, "metric_judgments")
    try:
        pair_verdicts = _validate_pairwise_multiplicity(
            records["judgment"], unblinded.get("pairs", []),
            pair_packet_hashes=unblinded.get("pair_packets", {}))
    except EvaluationError as exc:
        _add_blocker(blockers, exc.code, exc.message, "pairwise_judgments")
    by_label_generation = {label: generation_id for generation_id, label in label_map.items()}
    generation_by_id = {g["generation_id"]: g for g in records["generation"]}
    pair_by_id = {pair["pair_id"]: pair for pair in unblinded.get("pairs", [])}
    for record in records["judgment"]:
        if record["judgment_type"] == "metric":
            generation_id = by_label_generation.get(record["metric"]["label"])
            generation = generation_by_id.get(generation_id)
            if generation and record["brief_id"] != generation["brief_id"]:
                _add_blocker(blockers, "invalid_judgment", "Metric judgment brief differs from its blind output", record["judgment_id"])
        else:
            pair = pair_by_id.get(record["pairwise"]["pair_id"])
            if pair and record["brief_id"] != pair["brief_id"]:
                _add_blocker(blockers, "invalid_judgment", "Pairwise judgment brief differs from its sealed pair", record["judgment_id"])
    for label, aggregate in aggregates.items():
        generation_id = by_label_generation.get(label)
        generation = generation_by_id.get(generation_id)
        if not generation:
            continue
        scores = aggregate["scores"]
        if scores["floor"]["unverified_items"]:
            _add_blocker(blockers, "unverified_floor_check", "Aggregated mandatory floor items remain unverified", generation_id)
        if generation["brief_id"] in {"B9", "B10"} and scores["fidelity"]["pin_drift"]:
            _add_blocker(blockers, "pinned_failure", "Pinned output has pin_drift; this is an outright loss/blocker", generation_id)
    audits_passed = _verify_audits(records["trace_audit"], records["transfer_trace"], records["generation"],
                                   records["judgment"], manifest, root, freeze_index, blockers,
                                   audit_paths={record["audit_id"]: path for path, record in raw_records["trace_audit"]})
    offline_passed = _verify_offline(records["generation"], records["transfer_trace"], records["trace_audit"],
                                     manifest, root, blockers)
    actual = _actual_counts(records, offline_passed)
    actual["audits_passed"] = audits_passed
    counts = manifest["expected_counts"]
    comparisons = {"outputs_completed": "expected_outputs", "capture_records_complete": "expected_capture_records",
                   "base_metric_judgments_valid": "expected_base_metric_judgments",
                   "pairwise_judgments_valid": "expected_pairwise_judgments", "traces_valid": "expected_traces",
                   "audits_passed": "expected_trace_audits"}
    for actual_name, expected_name in comparisons.items():
        if actual[actual_name] != counts[expected_name]:
            code = {"outputs_completed": "missing_generation", "capture_records_complete": "missing_capture",
                    "base_metric_judgments_valid": "missing_metric_judgment",
                    "pairwise_judgments_valid": "missing_pairwise_judgment",
                    "traces_valid": "missing_reference_trace", "audits_passed": "missing_audit"}[actual_name]
            _add_blocker(blockers, code, f"{actual_name}={actual[actual_name]}, expected {counts[expected_name]}", actual_name)
            actual["missing"].append(actual_name)
    if actual["actual_adjudications"] > counts["expected_outputs"]:
        _add_blocker(blockers, "adjudication_multiplicity_invalid", "More adjudications than outputs", "judgments")
    if mode == "final":
        if not tasks_path or not pilot_corrections_path or not final_matrix_path:
            dependency = {"status": "fail", "corrections_path": str(pilot_corrections_path) if pilot_corrections_path else None,
                          "tasks_path": str(tasks_path) if tasks_path else None,
                          "matrix_path": str(final_matrix_path) if final_matrix_path else None,
                          "checked_task_ids": [], "checked_correction_ids": [], "unresolved": [],
                          "blockers": ["correction_unresolved", "correction_matrix_missing", "correction_task_missing_in_dag"]}
        else:
            dependency = verify_dependency_check(tasks_path, pilot_corrections_path, final_matrix_path,
                                                  final_phase_id=manifest["phase_id"])
        for code in dependency["blockers"]:
            _add_blocker(blockers, code, "T502 correction/DAG/matrix dependency validation failed", "dependency_check")
    else:
        dependency = _not_applicable_dependency(tasks_path, pilot_corrections_path, final_matrix_path)
    actual["invalid"] = sorted({item["scope"] for item in blockers if item["code"] not in MISSING_OR_INVALID})
    codes = {item["code"] for item in blockers}
    status = "blocked_environment" if "blocked_environment" in codes else ("fail" if blockers else "pass")
    report = {"schema_version": "1.0", "kind": "validation_report", "phase": mode,
              "phase_id": manifest["phase_id"], "validated_at": utc_now(), "status": status,
              "blockers": blockers, "dependency_check": dependency, "actual": actual,
              "freeze_index_sha256": state["evidence_freeze"]["freeze_index_sha256"],
              "tasks_path": str(tasks_path) if tasks_path else None,
              "pilot_corrections_path": str(pilot_corrections_path) if pilot_corrections_path else None,
              "final_matrix_path": str(final_matrix_path) if final_matrix_path else None,
              "producer": helper_producer()}
    write_json(root / "validation-report.json", report)
    run_status_path = root / "run_status.json"
    run_status = read_json(run_status_path) if run_status_path.is_file() else initial_run_status(manifest)
    run_status.update({"updated_at": report["validated_at"],
                       "status": "blocked_environment" if status == "blocked_environment" else ("failed" if blockers else "validated"),
                       "actual": actual, "blockers": blockers, "dependency_check": dependency})
    run_status["steps"].update({"validation": "complete" if not blockers else "blocked",
                                "scoring": "incomplete", "audit": "complete" if audits_passed == counts["expected_trace_audits"] and "missing_audit" not in codes else "failed",
                                "offline_run": "complete" if offline_passed and not codes & {"offline_run_failed", "blocked_environment", "network_disabled_violation"} else ("blocked_environment" if "blocked_environment" in codes else "failed")})
    errors = validate_record(run_status, kind="run_status")
    if errors:
        raise EvaluationError("invalid_scoring_state", f"Internal run status invalid after validation: {errors[:8]}")
    write_json(run_status_path, run_status)
    return report


def validate_phase(phase_dir: str | os.PathLike[str], mode: str,
                   tasks_path: str | os.PathLike[str] | None = None,
                   pilot_corrections_path: str | os.PathLike[str] | None = None,
                   final_matrix_path: str | os.PathLike[str] | None = None) -> list[dict[str, Any]]:
    return validate_phase_report(phase_dir, mode, tasks_path, pilot_corrections_path, final_matrix_path)["blockers"]


def _participant_summaries(manifest: Mapping[str, Any], unblinded: Mapping[str, Any],
                           records: Mapping[str, Sequence[Mapping[str, Any]]]) -> tuple[
                               dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    aggregates = _validate_metric_multiplicity(
        records["judgment"], unblinded["labels"].values(), manifest,
        expected_packets={label: packet["packet_sha256"] for label, packet in unblinded.get("packets", {}).items()},
        generation_threads=[generation["context"]["thread_id"] for generation in records["generation"]])
    generations = {record["generation_id"]: record for record in records["generation"]}
    observations_by_participant: dict[str, list[dict[str, Any]]] = {}
    aggregate_by_generation: dict[str, dict[str, Any]] = {}
    for generation_id, label in unblinded["labels"].items():
        generation = generations[generation_id]
        aggregate = aggregates[label]
        aggregate_by_generation[generation_id] = aggregate
        observation = {"generation_id": generation_id, "brief_id": generation["brief_id"],
                       "participant_id": generation["participant_id"], "scores": aggregate["scores"],
                       "aggregate": aggregate}
        observations_by_participant.setdefault(generation["participant_id"], []).append(observation)
    summaries: dict[str, dict[str, Any]] = {}
    for participant in manifest["participants"]:
        if participant["availability"] != "included":
            continue
        participant_id = participant["participant_id"]
        observations = observations_by_participant.get(participant_id, [])
        if not observations:
            raise EvaluationError("invalid_scoring_state", f"No scoreable outputs for {participant_id}")
        diversity = diversity_metrics(observations)
        summaries[participant_id] = {
            "participant_id": participant_id, "role": participant["role"], "version": participant["version"],
            "outputs_scored": len(observations),
            "mean_tells": sum(item["scores"]["tells"]["count"] for item in observations) / len(observations),
            "mean_floor": sum(item["scores"]["floor"]["violations"] for item in observations) / len(observations),
            "mean_fidelity": sum(item["scores"]["fidelity"]["percent"] for item in observations) / len(observations),
            "mean_craft": sum(craft_mean(item) for item in observations) / len(observations),
            "hit_count": diversity["hit_count"], "mean_matching_axes": diversity["mean_matching_axes"],
            "diversity_details": diversity, "observations": observations,
        }
    return summaries, aggregate_by_generation, {"observations": observations_by_participant}


def _pair_statistics(manifest: Mapping[str, Any], unblinded: Mapping[str, Any],
                     records: Mapping[str, Sequence[Mapping[str, Any]]], *, pilot: bool) -> dict[str, dict[str, Any]]:
    verdicts = _validate_pairwise_multiplicity(
        records["judgment"], unblinded["pairs"], pair_packet_hashes=unblinded.get("pair_packets", {}))
    by_pair = {pair["pair_id"]: pair for pair in unblinded["pairs"]}
    grouped: dict[str, dict[str, list[tuple[Mapping[str, Any], Mapping[str, Any]]]]] = {}
    for pair_id, verdict in verdicts.items():
        pair = by_pair[pair_id]
        grouped.setdefault(pair["rival_id"], {}).setdefault(pair["brief_id"], []).append((pair, verdict))
    result = {}
    for rival in manifest["included_rivals"]:
        brief_groups = grouped.get(rival, {})
        stats = {"rival_id": rival, "pairs_total": 0, "helix_pair_wins": 0, "rival_pair_wins": 0,
                 "ties": 0, "invalid": 0, "helix_brief_wins": 0, "rival_brief_wins": 0,
                 "briefs_with_valid_pairs": 0, "briefs_evaluated": len(brief_groups), "pairs": []}
        for brief_id, pairs in sorted(brief_groups.items()):
            stats["briefs_with_valid_pairs"] += 1
            for pair, verdict in pairs:
                outcome = verdict["verdict"]
                stats["pairs_total"] += 1
                stats[{"helix": "helix_pair_wins", "rival": "rival_pair_wins", "tie": "ties"}[outcome]] += 1
                stats["pairs"].append({"pair_id": pair["pair_id"], "brief_id": brief_id, "outcome": outcome})
            if not pilot:
                helix = sum(verdict["verdict"] == "helix" for _, verdict in pairs)
                comparison = sum(verdict["verdict"] == "rival" for _, verdict in pairs)
                stats["helix_brief_wins"] += helix >= 2
                stats["rival_brief_wins"] += comparison >= 2
        result[rival] = stats
    return result


def _public_pair_stats(stats: Mapping[str, Any], *, pilot: bool) -> dict[str, Any]:
    if pilot:
        return {name: stats[name] for name in ("rival_id", "pairs_total", "helix_pair_wins",
                                              "rival_pair_wins", "ties", "invalid", "briefs_evaluated")}
    return {name: stats[name] for name in ("helix_pair_wins", "rival_pair_wins", "ties", "invalid",
                                          "helix_brief_wins", "rival_brief_wins", "briefs_with_valid_pairs")}


def _pilot_diagnostic(report: Mapping[str, Any], phase_dir: Path) -> tuple[str, list[str]]:
    codes = {item["code"] for item in report["blockers"]}
    if "blocked_environment" in codes:
        return "blocked_environment", [item["message"] for item in report["blockers"]]
    corrections_path = phase_dir / "corrections.json"
    findings: list[str] = []
    if corrections_path.is_file():
        corrections = read_json(corrections_path)
        if not validate_record(corrections, kind="correction_manifest"):
            findings = [item["correction_id"] for item in corrections["corrections"]]
    if report["blockers"]:
        if codes & MISSING_OR_INVALID:
            return "incomplete", [f"{item['code']}:{item['scope']}" for item in report["blockers"]]
        return "diagnostic_corrections_required", [f"{item['code']}:{item['scope']}" for item in report["blockers"]]
    if findings:
        return "diagnostic_corrections_required", findings
    return "diagnostic_no_findings", []


def evaluate_gate(phase_result: Mapping[str, Any],
                  validation_blockers: Sequence[Mapping[str, Any]] = (), *,
                  expected_rival_ids: Sequence[str] | None = None,
                  expected_phase_id: str | None = None) -> dict[str, Any]:
    phase = phase_result["phase"]
    if phase == "pilot":
        return {"status": "not_applicable_pilot", "blockers": [item["code"] for item in validation_blockers],
                "losses": [], "corrections_required": bool(validation_blockers)
                or phase_result.get("diagnostic_verdict") == "diagnostic_corrections_required"}
    verdicts = list(phase_result.get("rival_verdicts", []))
    actual_ids = [item.get("rival_id") for item in verdicts]
    structural_error = (
        expected_rival_ids is None or expected_phase_id is None
        or phase_result.get("phase_id") != expected_phase_id
        or len(actual_ids) != len(set(actual_ids))
        or len(verdicts) != len(expected_rival_ids or [])
        or set(actual_ids) != set(expected_rival_ids or [])
        or any(item.get("verdict") not in {"win", "draw", "loss", "incomplete"} for item in verdicts)
        or not expected_rival_ids
    )
    blockers = sorted({item["code"] for item in validation_blockers}
                      | ({"invalid_scoring_state"} if structural_error else set()))
    losses = sorted(item["rival_id"] for item in verdicts if item.get("verdict") == "loss")
    incomplete = sorted(item["rival_id"] for item in verdicts if item.get("verdict") == "incomplete")
    if "blocked_environment" in blockers:
        status = "blocked_environment"
    elif incomplete or any(code in MISSING_OR_INVALID | {"invalid_scoring_state", "unverified_floor_check"} for code in blockers):
        status = "incomplete"
    elif blockers or losses:
        status = "fail"
    else:
        status = "pass"
    return {"status": status, "blockers": blockers, "losses": losses,
            "corrections_required": bool(blockers or losses)}


def _final_scoring_components(manifest: Mapping[str, Any], summaries: Mapping[str, Any],
                              pair_stats: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    participants = []
    for participant in manifest["participants"]:
        if participant["availability"] != "included":
            continue
        participant_id = participant["participant_id"]
        if participant_id not in summaries:
            raise EvaluationError("invalid_scoring_state", f"Missing current participant scores: {participant_id}")
        summary = summaries[participant_id]
        participants.append({key: summary[key] for key in (
            "participant_id", "role", "version", "outputs_scored", "mean_tells",
            "mean_floor", "mean_fidelity", "mean_craft", "hit_count", "mean_matching_axes")})
    candidate = summaries["helix-design"]
    pinned = {brief_id: [item["scores"] for item in candidate["observations"] if item["brief_id"] == brief_id]
              for brief_id in ("B9", "B10")}
    verdicts = []
    for rival in manifest["included_rivals"]:
        if rival not in summaries or rival not in pair_stats:
            raise EvaluationError("invalid_scoring_state", f"Missing current rival scores/pairs: {rival}")
        verdict = score_rival(candidate, summaries[rival], pair_stats[rival], pinned)
        # Public results carry only the final schema's compact counters. Rich pair
        # details remain ephemeral verification inputs, not extra result properties.
        verdict["pair_stats"] = _public_pair_stats(pair_stats[rival], pilot=False)
        verdict["rival_id"] = rival
        verdicts.append(verdict)
    return participants, verdicts


def score_phase(phase_dir: str | os.PathLike[str]) -> dict[str, Any]:
    root = Path(phase_dir).resolve()
    manifest = _phase_manifest(root)
    stored = root / "validation-report.json"
    if not stored.is_file():
        raise EvaluationError("invalid_scoring_state", "validate-phase must run before score")
    previous = read_json(stored)
    report = validate_phase_report(root, manifest["phase"], previous.get("tasks_path"),
                                   previous.get("pilot_corrections_path"), previous.get("final_matrix_path"))
    if manifest["phase"] == "final" and report["blockers"]:
        raise EvaluationError("invalid_scoring_state",
                              "Full scoring requires passing full validation; blockers: "
                              + ", ".join(sorted({item["code"] for item in report["blockers"]})))
    unblinded = read_json(root / "unblinded.json")
    raw = _load_record_sets(root)
    records = {kind: [record for _, record in items] for kind, items in raw.items()}
    scoreable = False
    try:
        summaries, aggregate_by_generation, _ = _participant_summaries(manifest, unblinded, records)
        pair_stats = _pair_statistics(manifest, unblinded, records, pilot=manifest["phase"] == "pilot")
        scoreable = True
    except EvaluationError:
        if manifest["phase"] == "final":
            raise
        summaries, aggregate_by_generation, pair_stats = {}, {}, {}
    counts = manifest["expected_counts"]
    participants = []
    for participant_id, summary in summaries.items():
        participants.append({key: summary[key] for key in ("participant_id", "role", "version", "outputs_scored",
                                                           "mean_tells", "mean_floor", "mean_fidelity", "mean_craft",
                                                           "hit_count", "mean_matching_axes")})
    verdicts = []
    pilot_stats = []
    if manifest["phase"] == "final":
        participants, verdicts = _final_scoring_components(manifest, summaries, pair_stats)
    else:
        pilot_stats = [_public_pair_stats(pair_stats[rival], pilot=True) for rival in manifest["included_rivals"] if rival in pair_stats]
    diagnostic, findings = _pilot_diagnostic(report, root) if manifest["phase"] == "pilot" else (None, [])
    provisional = {"phase": manifest["phase"], "phase_id": manifest["phase_id"],
                   "rival_verdicts": verdicts, "diagnostic_verdict": diagnostic}
    gate = evaluate_gate(provisional, report["blockers"],
                         expected_rival_ids=manifest["included_rivals"], expected_phase_id=manifest["phase_id"])
    unavailable = sorted(set(manifest.get("limitations", []) + [item["message"] for item in report["blockers"]]
                             + [limit for capture in records["capture"] for limit in capture["limitations"]]))
    if not scoreable:
        unavailable.append("Metrics could not be aggregated from complete mandatory evidence; no scores were synthesized")
    result = {"schema_version": "1.0", "kind": "phase_result", "phase": manifest["phase"],
              "phase_id": manifest["phase_id"], "generated_at": utc_now(),
              "rubric_version": manifest["rubric"]["version"], "rubric_sha256": manifest["rubric"]["sha256"],
              "counts": {"outputs": counts["expected_outputs"], "participants": counts["included_participants"],
                         "included_rivals": counts["included_rivals"], "briefs": len(counts["briefs"]),
                         "runs_per_brief": counts["runs_per_brief"]},
              "participants": participants, "rival_verdicts": verdicts, "gate": gate,
              "available_evidence": sorted(path.relative_to(root).as_posix() for kind, items in raw.items()
                                            for path, _ in items) + ["phase_manifest.json", "phase_state.json", "freeze_index.json",
                                                                     "blind_manifest.json", "unblinded.json", "unblinding-receipt.json",
                                                                     "validation-report.json"],
              "unavailable_checks": sorted(set(unavailable)), "limitations": manifest.get("limitations", []),
              "producer": helper_producer(), "diagnostic_verdict": diagnostic,
              "diagnostic_findings": findings, "pilot_pair_stats": pilot_stats,
              "dependency_check": report["dependency_check"]}
    errors = validate_record(result, kind="phase_result")
    if errors:
        raise EvaluationError("invalid_scoring_state", f"Internal phase result invalid: {errors[:10]}")
    write_json(root / "phase_result.json", result)
    run_status_path = root / "run_status.json"
    run_status = read_json(run_status_path)
    run_status.update({"updated_at": result["generated_at"], "status": "scored" if not report["blockers"] else run_status["status"]})
    run_status["steps"].update({"scoring": "complete", "gate": gate["status"]})
    run_status["gate"] = {"status": gate["status"],
                          "verdicts": [{"rival_id": item["rival_id"], "verdict": item["verdict"],
                                       "conditions": item["conditions"], "pinned_failure": item["pinned_failure"],
                                       "blockers": item["blockers"]} for item in verdicts],
                          "corrections_required": gate["corrections_required"]}
    errors = validate_record(run_status, kind="run_status")
    if errors:
        raise EvaluationError("invalid_scoring_state", f"Internal scored run status invalid: {errors[:8]}")
    write_json(run_status_path, run_status)
    return result


# Contract-friendly function name; this still requires a prior validate-phase.
score = score_phase


def gate_phase(phase_dir: str | os.PathLike[str], mode: str,
               tasks_path: str | os.PathLike[str] | None = None,
               pilot_corrections_path: str | os.PathLike[str] | None = None,
               final_matrix_path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    root = Path(phase_dir).resolve()
    result_path = root / "phase_result.json"
    if not result_path.is_file():
        raise EvaluationError("invalid_scoring_state", "score must produce phase_result.json before gate")
    result = read_json(result_path)
    manifest = _phase_manifest(root)
    errors = validate_record(result, kind="phase_result")
    if errors or result["phase"] != mode:
        raise EvaluationError("invalid_scoring_state", f"Invalid phase result for gate: {errors[:8]}")
    report = validate_phase_report(root, mode, tasks_path, pilot_corrections_path, final_matrix_path)
    gate_blockers = list(report["blockers"])
    if mode == "final":
        # Never trust a merely schema-valid, stale or fabricated result. Recompute the
        # scored components from current frozen evidence before comparing them.
        try:
            manifest = _phase_manifest(root)
            unblinded = read_json(root / "unblinded.json")
            raw = _load_record_sets(root)
            records = {kind: [record for _, record in items] for kind, items in raw.items()}
            summaries, _, _ = _participant_summaries(manifest, unblinded, records)
            pairs = _pair_statistics(manifest, unblinded, records, pilot=False)
            expected_participants, expected_verdicts = _final_scoring_components(manifest, summaries, pairs)
            expected_counts = {"outputs": manifest["expected_counts"]["expected_outputs"],
                               "participants": manifest["expected_counts"]["included_participants"],
                               "included_rivals": len(manifest["included_rivals"]),
                               "briefs": len(manifest["expected_counts"]["briefs"]),
                               "runs_per_brief": manifest["expected_counts"]["runs_per_brief"]}
            stale = (
                not _json_equal(result.get("participants"), expected_participants)
                or not _json_equal(result.get("rival_verdicts"), expected_verdicts)
                or result.get("counts") != expected_counts
                or result.get("rubric_version") != manifest["rubric"]["version"]
                or result.get("rubric_sha256") != manifest["rubric"]["sha256"]
            )
            if stale:
                _add_blocker(gate_blockers, "invalid_scoring_state",
                             "phase_result does not match a fresh recomputation of the current frozen evidence", "phase_result")
        except (EvaluationError, KeyError, OSError, ValueError) as exc:
            _add_blocker(gate_blockers, "invalid_scoring_state",
                         f"Cannot recompute current final score evidence: {exc}", "phase_result")
    gate = evaluate_gate(result, gate_blockers, expected_rival_ids=manifest["included_rivals"],
                         expected_phase_id=manifest["phase_id"])
    result["gate"] = gate
    result["dependency_check"] = report["dependency_check"]
    write_json(result_path, result)
    run_status_path = root / "run_status.json"
    run_status = read_json(run_status_path)
    run_status["updated_at"] = utc_now()
    run_status["status"] = "complete" if gate["status"] in {"pass", "not_applicable_pilot"} else ("blocked_environment" if gate["status"] == "blocked_environment" else "failed")
    run_status["steps"]["gate"] = gate["status"]
    run_status["gate"]["status"] = gate["status"]
    run_status["gate"]["corrections_required"] = gate["corrections_required"]
    run_status["dependency_check"] = report["dependency_check"]
    write_json(run_status_path, run_status)
    return gate


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-record", help="Validate one real JSON record against the checked-in schema")
    validate.add_argument("--schema", default=str(SCHEMA_PATH))
    validate.add_argument("--input", required=True)
    init = commands.add_parser("init-phase", help="Initialize a unique frozen phase directory; does not generate outputs")
    init.add_argument("--phase", choices=("pilot", "final"), required=True)
    init.add_argument("--phase-id", required=True)
    init.add_argument("--date", required=True)
    init.add_argument("--manifest", required=True)
    init.add_argument("--repo-root", default=str(REPO_ROOT), help=argparse.SUPPRESS)
    for name in ("capture", "seal", "freeze-evidence", "unblind", "score"):
        command = commands.add_parser(name)
        command.add_argument("--phase-dir", required=True)
        if name == "seal":
            command.add_argument("--label-seed", required=True)
            command.add_argument("--key", required=True)
        if name == "unblind":
            command.add_argument("--key", required=True)
    for name in ("validate-phase", "gate"):
        command = commands.add_parser(name)
        command.add_argument("--phase-dir", required=True)
        command.add_argument("--mode", choices=("pilot", "final"), required=True)
        command.add_argument("--tasks")
        command.add_argument("--pilot-corrections")
        command.add_argument("--final-matrix")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "validate-record":
            record = read_json(args.input)
            schema = load_schema(args.schema)
            errors = validate_record(record, schema)
            if isinstance(record, dict) and record.get("kind") == "phase_manifest" and not errors:
                errors = validate_manifest(record, schema)
            print(json.dumps({"status": "pass" if not errors else "fail", "errors": errors}, indent=2))
            return 0 if not errors else 1
        if args.command == "init-phase":
            destination = init_phase(args.phase, args.phase_id, args.date, read_json(args.manifest), args.repo_root)
            print(json.dumps({"status": "initialized", "phase_dir": str(destination),
                              "models_executed": False}, indent=2))
            return 0
        if args.command == "capture":
            records = capture_phase(args.phase_dir)
            failures = sum(record["status"] != "complete" for record in records)
            print(json.dumps({"status": "complete" if not failures else "incomplete", "captures": len(records),
                              "failed_or_unavailable": failures, "models_executed": False}, indent=2))
            return 0 if not failures else 1
        if args.command == "seal":
            key_hash = seal_labels_and_pairs(args.phase_dir, args.label_seed, args.key)
            print(json.dumps({"status": "sealed", "key_sha256": key_hash}, indent=2))
            return 0
        if args.command == "freeze-evidence":
            index = freeze_evidence(args.phase_dir)
            print(json.dumps({"status": "frozen", "entries": len(index["entries"]),
                              "freeze_index_sha256": sha256_file(Path(args.phase_dir) / "freeze_index.json")}, indent=2))
            return 0
        if args.command == "unblind":
            mapping = unblind(args.phase_dir, args.key)
            print(json.dumps({"status": "unblinded", "outputs": len(mapping["labels"])}, indent=2))
            return 0
        if args.command == "validate-phase":
            if args.mode == "final" and not (args.tasks and args.pilot_corrections and args.final_matrix):
                raise EvaluationError("invalid_scoring_state", "Final validation requires --tasks, --pilot-corrections and --final-matrix")
            report = validate_phase_report(args.phase_dir, args.mode, args.tasks,
                                           args.pilot_corrections, args.final_matrix)
            print(json.dumps({"status": report["status"], "blockers": report["blockers"],
                              "dependency_check": report["dependency_check"], "actual": report["actual"]}, indent=2))
            return 0 if report["status"] == "pass" else 1
        if args.command == "score":
            result = score_phase(args.phase_dir)
            print(json.dumps({"status": "scored", "phase": result["phase"],
                              "diagnostic_verdict": result["diagnostic_verdict"],
                              "rival_verdicts": result["rival_verdicts"],
                              "models_executed": False}, indent=2))
            return 0
        if args.command == "gate":
            if args.mode == "final" and not (args.tasks and args.pilot_corrections and args.final_matrix):
                raise EvaluationError("invalid_scoring_state", "Final gate requires --tasks, --pilot-corrections and --final-matrix")
            gate = gate_phase(args.phase_dir, args.mode, args.tasks, args.pilot_corrections, args.final_matrix)
            print(json.dumps(gate, indent=2))
            return 0 if args.mode == "final" and gate["status"] == "pass" else 1
    except (EvaluationError, OSError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, EvaluationError):
            error = {"status": "error", "code": exc.code, "message": exc.message}
        else:
            error = {"status": "error", "code": "invalid_scoring_state", "message": str(exc)}
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
