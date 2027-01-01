#!/usr/bin/env python3
"""Dependency-free executable-reference validation and opt-in index generation."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import errno
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from urllib.parse import unquote

VALIDATOR_VERSION = "1.0.0"
BASES = ("swiss", "editorial", "brutalist", "product-geometry", "immersive-webgl", "craft-restraint")
MEDIA = ("web", "native-gui", "static")
NATIVE_IDS = (
    "brutalist-diagnostic",
    "product-geometry-instrument",
    "immersive-controller",
    "craft-annotation",
)
INITIAL_IDS = (
    "swiss-availability", "swiss-measure", "editorial-reading", "editorial-sequence",
    "brutalist-diagnostic", "brutalist-notice", "product-geometry-spec",
    "product-geometry-instrument", "immersive-progressive", "immersive-controller",
    "craft-annotation", "craft-restraint-proof",
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXACT_VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+_-]*$")
NETWORK_RE = re.compile(
    r"(?:\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\s*\(|\bEventSource\s*\(|"
    r"\bsendBeacon\s*\(|\burllib\.(?:request|parse)|\brequests\.|\bhttpx\.|"
    r"\bsocket(?:\.create_connection|\s*\()|\bhttps?://|@import\s|url\s*\(\s*['\"]?//)"
)
PACKAGE_SUFFIXES = {".py", ".js", ".mjs", ".html", ".css", ".sh", ".svg"}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_bytes(value):
    return hashlib.sha256(value).hexdigest()


def _json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def _error(code, path, message):
    return {"code": code, "path": path, "message": message}


def _valid_datetime(value, date_only=False):
    if not isinstance(value, str):
        return False
    try:
        if date_only:
            datetime.strptime(value, "%Y-%m-%d")
        else:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate_against_schema(instance, schema, root_schema=None, location="$"):
    """Validate the intentionally small JSON Schema subset declared in schema.json."""
    root_schema = root_schema or schema
    errors = []
    if "$ref" in schema:
        target = root_schema
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            return [_error("schema_ref", location, f"unsupported reference {ref}")]
        for segment in ref[2:].split("/"):
            target = target[segment.replace("~1", "/").replace("~0", "~")]
        return validate_against_schema(instance, target, root_schema, location)
    if "allOf" in schema:
        for index, child in enumerate(schema["allOf"]):
            errors.extend(validate_against_schema(instance, child, root_schema, f"{location}.allOf[{index}]"))
    if "anyOf" in schema:
        outcomes = [validate_against_schema(instance, child, root_schema, location) for child in schema["anyOf"]]
        if all(outcomes):
            errors.append(_error("schema_any_of", location, "value does not match any permitted schema"))
    if "oneOf" in schema:
        outcomes = [validate_against_schema(instance, child, root_schema, location) for child in schema["oneOf"]]
        if sum(not outcome for outcome in outcomes) != 1:
            errors.append(_error("schema_one_of", location, "value does not match exactly one permitted schema"))
    if "if" in schema:
        branch = "then" if not validate_against_schema(instance, schema["if"], root_schema, location) else "else"
        if branch in schema:
            errors.extend(validate_against_schema(instance, schema[branch], root_schema, location))
    if "not" in schema and not validate_against_schema(instance, schema["not"], root_schema, location):
        errors.append(_error("schema_not", location, "value matches a forbidden schema"))
    if "const" in schema and instance != schema["const"]:
        errors.append(_error("schema_const", location, f"expected {schema['const']!r}"))
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(_error("schema_enum", location, f"expected one of {schema['enum']}"))
    expected_type = schema.get("type")
    if expected_type:
        choices = expected_type if isinstance(expected_type, list) else [expected_type]
        actual = _json_type(instance)
        compatible = actual in choices or (actual == "integer" and "number" in choices)
        if not compatible:
            errors.append(_error("schema_type", location, f"expected {choices}, got {actual}"))
            return errors
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(_error("schema_required", f"{location}.{key}", "required field is missing"))
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in sorted(set(instance) - set(properties)):
                errors.append(_error("schema_additional_property", f"{location}.{key}", "unknown field"))
        for key, child in properties.items():
            if key in instance:
                errors.extend(validate_against_schema(instance[key], child, root_schema, f"{location}.{key}"))
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            errors.append(_error("schema_min_length", location, "string must not be empty"))
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(_error("schema_pattern", location, "string has an invalid format"))
        if schema.get("format") == "date" and not _valid_datetime(instance, True):
            errors.append(_error("schema_date", location, "invalid RFC3339 date"))
        if schema.get("format") == "date-time" and not _valid_datetime(instance):
            errors.append(_error("schema_datetime", location, "invalid RFC3339 date-time"))
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            errors.append(_error("schema_min_items", location, "array has too few items"))
        if schema.get("uniqueItems"):
            encoded = [json.dumps(item, sort_keys=True) for item in instance]
            if len(encoded) != len(set(encoded)):
                errors.append(_error("schema_unique_items", location, "array items must be unique"))
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(validate_against_schema(item, schema["items"], root_schema, f"{location}[{index}]"))
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append(_error("schema_minimum", location, "number is below the exclusive minimum"))
    return errors


def _walk_values(value, key_names, location="$"):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in key_names and isinstance(child, str):
                yield location + "." + key, child
            yield from _walk_values(child, key_names, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk_values(child, key_names, f"{location}[{index}]")


def safe_package_path(package, raw, must_exist=True):
    """Return a contained path or a (code, message) failure; never follow an escape."""
    if not isinstance(raw, str) or not raw or raw.startswith(("/", "\\")) or "\\" in raw:
        return None, ("path_not_posix", f"not a normalized relative POSIX path: {raw!r}")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", raw) or raw.startswith("//"):
        return None, ("remote_path", f"URLs and schemes are not package-local paths: {raw}")
    if raw == ".":
        return package, None
    if "//" in raw:
        return None, ("path_not_normalized", f"empty path segment: {raw}")
    pure = PurePosixPath(raw)
    if str(pure) != raw or any(part in ("", ".", "..") for part in pure.parts):
        return None, ("path_traversal", f"path is not normalized beneath the package: {raw}")
    root = package.resolve()
    candidate = package.joinpath(*pure.parts)
    try:
        resolved = candidate.resolve(strict=must_exist)
    except FileNotFoundError:
        return None, ("path_missing", f"declared path does not exist: {raw}")
    try:
        resolved.relative_to(root)
    except ValueError:
        return None, ("path_symlink_escape", f"path resolves outside the package: {raw}")
    return resolved, None


def _require_path(errors, package, raw, location, must_exist=True):
    resolved, failure = safe_package_path(package, raw, must_exist)
    if failure:
        errors.append(_error(failure[0], location, failure[1]))
    return resolved


def _duplicates(values):
    seen = set()
    duplicates = set()
    for value in values:
        folded = value.casefold()
        if folded in seen:
            duplicates.add(value)
        seen.add(folded)
    return sorted(duplicates)


def _link_ids(errors, ids, known, location):
    for index, value in enumerate(ids or []):
        if value not in known:
            errors.append(_error("id_reference_missing", f"{location}[{index}]", f"unknown ID {value}"))


def _markdown_links(package):
    links = []
    for markdown in sorted(package.rglob("*.md")):
        if markdown.is_symlink():
            continue
        text = markdown.read_text(encoding="utf-8")
        for match in re.finditer(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip().split("#", 1)[0]
            if not target or re.match(r"^(?:https|mailto):", target):
                continue
            relative = os.path.relpath((markdown.parent / unquote(target)).resolve(), package.resolve())
            links.append((markdown, relative.replace(os.sep, "/")))
    return links


def package_fingerprint(package):
    """Hash package inputs, excluding causal trace/run records created after inspection."""
    entries = []
    for path in sorted(p for p in Path(package).rglob("*") if p.is_file() and not p.is_symlink()):
        relative = path.relative_to(package).as_posix()
        if relative.endswith(".trace.json") or relative == "offline-run.json":
            continue
        digest = bytes.fromhex(sha256_file(path))
        entries.extend((relative.encode("utf-8"), b"\0", str(path.stat().st_size).encode("ascii"), b"\0", digest))
    return hashlib.sha256(b"".join(entries)).hexdigest()


def _scan_network_assets(package):
    errors = []
    for path in sorted(p for p in package.rglob("*") if p.is_file() and not p.is_symlink()):
        if path.suffix not in PACKAGE_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for match in NETWORK_RE.finditer(text):
            errors.append(_error(
                "remote_asset_or_network_call",
                path.relative_to(package).as_posix(),
                f"potential network/runtime remote asset token: {match.group(0)}",
            ))
    return errors


def _validate_license(data, package):
    errors = []
    license_data = data["license_reuse"]
    if data["status"] == "ready" and (
        license_data["source_reuse_status"] == "blocked" or license_data["demo_reuse_status"] in ("blocked", "reference-only")
    ):
        errors.append(_error("license_blocked", "$.license_reuse", "ready demo lacks positive reuse status"))
    for index, component in enumerate(license_data["components"]):
        location = f"$.license_reuse.components[{index}]"
        expression = component["license_expression"]
        evidence = component["license_evidence_url_or_path"]
        original = component["origin"].casefold().startswith("original")
        if not original and not expression:
            errors.append(_error("license_expression_missing", location + ".license_expression", "reused component lacks an SPDX or documented license expression"))
        if not evidence:
            errors.append(_error("license_evidence_missing", location + ".license_evidence_url_or_path", "license evidence is required"))
        elif not evidence.startswith("https://"):
            _require_path(errors, package, evidence, location + ".license_evidence_url_or_path")
        if not component["copyright_holder"] or not component["permission_note"]:
            errors.append(_error("license_owner_missing", location, "copyright holder and permission note are required"))
        try:
            matches = [p for p in package.glob(component["path_glob"]) if p.is_file()]
        except ValueError:
            matches = []
        if not matches:
            errors.append(_error("license_asset_missing", location + ".path_glob", "component glob matches no package file"))
        if component["path_glob"].startswith(("http:", "https:", "/", "../")):
            errors.append(_error("path_traversal", location + ".path_glob", "component glob must stay package-local"))
    return errors


def _validate_native(data, package, expected_ids):
    errors = []
    if data["medium"] != "native-gui":
        return errors
    shell = data.get("native_shell")
    headless = data.get("headless_core")
    if not shell:
        return [_error("native_shell_missing", "$.native_shell", "native GUI requires an original shell despite passing headless evidence")]
    entry = _require_path(errors, package, shell["entrypoint"], "$.native_shell.entrypoint")
    lock = _require_path(errors, package, shell["dependency_lock"], "$.native_shell.dependency_lock")
    core = _require_path(errors, package, shell["core_model_entrypoint"], "$.native_shell.core_model_entrypoint")
    if shell["entrypoint"] != data["demo"]["entrypoint"]:
        errors.append(_error("native_entrypoint_mismatch", "$.demo.entrypoint", "demo entrypoint must be the native shell"))
    if PurePosixPath(shell["entrypoint"]).suffix.lower() in (".json", ".svg", ".html"):
        errors.append(_error("native_shell_missing", "$.native_shell.entrypoint", "a JSON/SVG/headless document is not a native shell"))
    if shell["shell_check_id"] != data["verification"]["check_id"]:
        errors.append(_error("shell_check_link_missing", "$.native_shell.shell_check_id", "shell check must reference the required verification check"))
    if headless:
        if headless["verification_check_id"] != data["verification"]["check_id"]:
            errors.append(_error("headless_check_link_missing", "$.headless_core.verification_check_id", "headless core must reference required verification"))
        _link_ids(errors, headless["expected_artifact_ids"], expected_ids, "$.headless_core.expected_artifact_ids")
        _require_path(errors, package, headless["entrypoint"], "$.headless_core.entrypoint")
    else:
        errors.append(_error("headless_core_missing", "$.headless_core", "native GUI needs separate deterministic headless evidence"))
    for index, dependency in enumerate(shell["dependencies"]):
        if not EXACT_VERSION_RE.fullmatch(dependency["version"]) or re.search(r"[~^*<>=]|\b(?:latest|any)\b", dependency["version"], re.I):
            errors.append(_error("dependency_not_exact", f"$.native_shell.dependencies[{index}].version", "native dependency must have an exact version pin"))
    if lock and lock.exists():
        try:
            lock_data = json.loads(lock.read_text(encoding="utf-8"))
            if not isinstance(lock_data, dict) or not isinstance(lock_data.get("dependencies"), list):
                raise ValueError("dependencies array missing")
            locked = {(item.get("name"), item.get("version"), item.get("source"), item.get("integrity_or_local_evidence")) for item in lock_data["dependencies"]}
            declared = {(item["name"], item["version"], item["source"], item["integrity_or_local_evidence"]) for item in shell["dependencies"]}
            if locked != declared:
                errors.append(_error("dependency_lock_mismatch", "$.native_shell.dependency_lock", "lock records must exactly match dependency pins and evidence"))
        except (OSError, ValueError, TypeError) as exc:
            errors.append(_error("dependency_lock_invalid", "$.native_shell.dependency_lock", str(exc)))
    if entry and core and entry.exists() and core.exists():
        source = entry.read_text(encoding="utf-8")
        module = Path(shell["core_model_entrypoint"]).name
        stem = Path(module).stem
        if module not in source and not re.search(rf"\b{re.escape(stem)}\b", source):
            errors.append(_error("native_core_linkage_missing", "$.native_shell.core_model_entrypoint", "native shell does not import or call its declared shared model"))
        for flow in shell["main_flow"]:
            if not re.search(rf"\b{re.escape(flow)}\b", source):
                errors.append(_error("native_main_flow_missing", "$.native_shell.main_flow", f"native shell lacks declared widget/scene/action {flow}"))
        if shell["adapter"].casefold() not in source.casefold():
            errors.append(_error("native_adapter_missing", "$.native_shell.adapter", "native source lacks the declared GUI adapter"))
    return errors


def validate_package(package, schema=None, root=None, run_checks=False, timing_report=None):
    package = Path(package).resolve()
    document = package / "reference.json"
    try:
        data = json.loads(document.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return {
            "reference_id": package.name, "status": "invalid",
            "errors": [_error("reference_document_invalid", "$", f"{document}: {exc}")],
            "state": "fail", "checks": [], "optional_checks": [],
        }
    if not isinstance(data, dict):
        return {
            "reference_id": package.name, "status": "invalid",
            "errors": [_error("reference_document_invalid", "$", f"{document}: expected JSON object, got {_json_type(data)}")],
            "state": "fail", "checks": [], "optional_checks": [],
        }
    schema = schema or json.loads((Path(__file__).resolve().parents[1] / "references/executable/schema.json").read_text(encoding="utf-8"))
    errors = validate_against_schema(data, schema)
    # Structural checks below are deliberately conditional so malformed fixtures produce
    # precise failures without a secondary exception masking the original schema error.
    if errors:
        for field, id_key in (("evidence", "evidence_id"), ("sources", "source_id")):
            records = data.get(field, [])
            if isinstance(records, list):
                identifiers = [item.get(id_key) for item in records if isinstance(item, dict) and isinstance(item.get(id_key), str)]
                for duplicate in _duplicates(identifiers):
                    errors.append(_error("duplicate_id", f"$.{field}", f"duplicate case-folded ID {duplicate}"))
        if data.get("medium") == "native-gui" and "native_shell" not in data:
            errors.append(_error("native_shell_missing", "$.native_shell", "native GUI requires an original shell despite passing headless evidence"))
        if data.get("status") == "ready" and not data.get("alternatives"):
            errors.append(_error("alternative_missing", "$.alternatives", "ready package needs a structural alternative"))
        item = {
            "reference_id": data.get("id", package.name), "data": data,
            "errors": errors, "state": "fail", "checks": [], "optional_checks": [],
        }
        if isinstance(data.get("id"), str):
            item.update({
                "atlas_base": data.get("atlas_base"), "medium": data.get("medium"),
                "status": data.get("status", "candidate"),
            })
        return item
    if data["id"] != package.name:
        errors.append(_error("package_id_mismatch", "$.id", "ID must equal package directory basename"))
    path_fields = {"path", "entrypoint", "content_fixture_path", "fixture_path", "dependency_lock", "core_model_entrypoint"}
    for location, raw in _walk_values(data, path_fields):
        if location.startswith("$.native_shell") or location.startswith("$.headless_core"):
            continue  # native validator adds contextual linkage errors
        _require_path(errors, package, raw, location)
    for location, raw in _walk_values(data, {"path_glob"}):
        if raw.startswith(("/", "../")) or ".." in PurePosixPath(raw).parts or "\\" in raw or "//" in raw:
            errors.append(_error("path_traversal", location, "license glob is not package-local"))
    for index, write in enumerate(data["demo"]["writes"]):
        if PurePosixPath(write).is_absolute() or ".." in PurePosixPath(write).parts or write.startswith("."):
            errors.append(_error("path_traversal", f"$.demo.writes[{index}]", "runtime writes must be relative scratch outputs"))
    fixture = _require_path(errors, package, data["demo"]["fixture_path"], "$.demo.fixture_path")
    fixture_hash = sha256_file(fixture) if fixture and fixture.exists() else None
    if fixture_hash != data["demo"]["content_fixture_sha256"]:
        errors.append(_error("content_fixture_hash_mismatch", "$.demo.content_fixture_sha256", "fixture bytes do not match the declared SHA-256"))
    if data["demo"]["network_required"] is not False:
        errors.append(_error("network_required", "$.demo.network_required", "core network access is forbidden"))
    source_ids = {record["source_id"] for record in data["sources"]}
    for duplicate in _duplicates([record["source_id"] for record in data["sources"]]):
        errors.append(_error("duplicate_id", "$.sources", f"duplicate case-folded source ID {duplicate}"))
    for index, source in enumerate(data["sources"]):
        if source["version"] is None and not source["version_note"]:
            errors.append(_error("version_note_missing", f"$.sources[{index}].version_note", "unversioned sources need an explicit reason"))
        for locator_index, locator in enumerate(source["locators"]):
            if not locator.startswith("https://") and (
                "/" in locator or PurePosixPath(locator.split("#", 1)[0]).suffix
            ):
                _require_path(errors, package, locator.split("#", 1)[0], f"$.sources[{index}].locators[{locator_index}]")
    evidence = {record["evidence_id"]: record for record in data["evidence"]}
    for duplicate in _duplicates([record["evidence_id"] for record in data["evidence"]]):
        errors.append(_error("duplicate_id", "$.evidence", f"duplicate case-folded evidence ID {duplicate}"))
    for evidence_id, record in evidence.items():
        _link_ids(errors, record["source_ids"], source_ids, f"$.evidence[{evidence_id}].source_ids")
        label = record["label"]
        if label == "observed":
            if record["observation_scope"] == "none":
                errors.append(_error("evidence_observation_missing", f"$.evidence[{evidence_id}]", "observed evidence needs a direct observation scope"))
            for field in ("artifact_sha256", "observed_at", "tool", "locator"):
                if record[field] is None:
                    errors.append(_error("evidence_upgrade_missing_fields", f"$.evidence[{evidence_id}].{field}", "observed evidence requires hash/time/tool/locator"))
            if record["observation_scope"] == "source" and re.search(r"\b(?:pixel|rendered pixels|visual render)\b", record["claim"], re.I):
                errors.append(_error("evidence_scope_upgrade", f"$.evidence[{evidence_id}].claim", "source-only evidence cannot support render claims"))
            if record["locator"] and not record["locator"].startswith("https://"):
                observed_path = _require_path(errors, package, record["locator"].split("#", 1)[0], f"$.evidence[{evidence_id}].locator")
                if observed_path and observed_path.exists() and sha256_file(observed_path) != record["artifact_sha256"]:
                    errors.append(_error("evidence_artifact_hash_mismatch", f"$.evidence[{evidence_id}].artifact_sha256", "observed local artifact hash differs from the cited bytes"))
        elif record["observation_scope"] != "none":
            errors.append(_error("evidence_upgrade", f"$.evidence[{evidence_id}].observation_scope", f"{label} evidence cannot claim a direct observation scope"))
        if record["artifact_sha256"] is not None and not SHA256_RE.fullmatch(record["artifact_sha256"]):
            errors.append(_error("artifact_hash_invalid", f"$.evidence[{evidence_id}].artifact_sha256", "artifact hash must be SHA-256"))
    for choice_index, choice in enumerate(data["observed_choices"]):
        if not choice["source_locator"].startswith("https://"):
            _require_path(errors, package, choice["source_locator"].split("#", 1)[0], f"$.observed_choices[{choice_index}].source_locator")
        _link_ids(errors, choice["evidence_ids"], evidence.keys(), f"$.observed_choices[{choice_index}].evidence_ids")
        linked = [evidence[item] for item in choice["evidence_ids"] if item in evidence]
        if not any(item["label"] == "observed" for item in linked):
            errors.append(_error("observed_choice_missing_observation", f"$.observed_choices[{choice_index}]", "each choice requires at least one observed record"))
    terms = {record["term"] for record in data["terminology"]}
    for index, term in enumerate(data["terminology"]):
        _link_ids(errors, term["evidence_ids"], evidence.keys(), f"$.terminology[{index}].evidence_ids")
    transfer = data["transfer"]
    _link_ids(errors, transfer["design_problem_slugs"], data["design_problems"], "$.transfer.design_problem_slugs")
    _link_ids(errors, transfer["evidence_ids"], evidence.keys(), "$.transfer.evidence_ids")
    if not any(evidence[item]["label"] == "inferred" for item in transfer["evidence_ids"] if item in evidence):
        errors.append(_error("transfer_hypothesis_missing", "$.transfer.evidence_ids", "a proposed transfer must identify its inferred hypothesis"))
    if not any(evidence[item]["label"] in ("published", "observed") for item in transfer["evidence_ids"] if item in evidence):
        errors.append(_error("transfer_source_missing", "$.transfer.evidence_ids", "imported transfer facts require published or observed evidence"))
    verification_ids = {data["verification"]["check_id"]} | {item["check_id"] for item in data["optional_checks"]}
    for index, decision in enumerate(transfer["decisions"]):
        _link_ids(errors, decision["terminology_terms"], terms, f"$.transfer.decisions[{index}].terminology_terms")
        _link_ids(errors, decision["verification_ids"], verification_ids, f"$.transfer.decisions[{index}].verification_ids")
    provenance = data["provenance"]
    for index, local in enumerate(provenance["local_evidence"]):
        local_path = _require_path(errors, package, local["path"], f"$.provenance.local_evidence[{index}].path")
        if local_path and local_path.exists() and sha256_file(local_path) != local["sha256"]:
            errors.append(_error("provenance_hash_mismatch", f"$.provenance.local_evidence[{index}].sha256", "local evidence hash differs from file bytes"))
    expected = {record["expected_id"]: record for record in data["expected"]}
    for index, record in enumerate(data["expected"]):
        expected_path = _require_path(errors, package, record["path"], f"$.expected[{index}].path")
        declaration = record["sha256_or_assertions"]
        if isinstance(declaration, str):
            if not SHA256_RE.fullmatch(declaration):
                errors.append(_error("expected_hash_invalid", f"$.expected[{index}].sha256_or_assertions", "expected artifact hash/assertion must be declared explicitly"))
            elif expected_path and expected_path.exists() and sha256_file(expected_path) != declaration:
                errors.append(_error("expected_hash_mismatch", f"$.expected[{index}].sha256_or_assertions", "expected artifact bytes do not match declared hash"))
        if record["kind"] == "original-capture" and re.search(r"third.party|upstream screenshot|source screenshot", record["origin"], re.I):
            errors.append(_error("third_party_capture", f"$.expected[{index}].origin", "third-party screenshots cannot be expected evidence"))
        if expected_path and expected_path.exists():
            suffix = expected_path.suffix.lower()
            try:
                if record["media_type"] == "application/json" or suffix == ".json":
                    json.loads(expected_path.read_text(encoding="utf-8"))
                elif record["media_type"] in ("image/svg+xml", "application/xml") or suffix in (".svg", ".xml"):
                    import xml.etree.ElementTree as ET
                    ET.parse(expected_path)
                else:
                    with expected_path.open("rb") as stream:
                        stream.read(1)
            except Exception as exc:
                errors.append(_error("expected_open_failed", f"$.expected[{index}].path", f"entry_open failed: {exc}"))
    if data["status"] == "ready" and len(data["alternatives"]) < 1:
        errors.append(_error("alternative_missing", "$.alternatives", "ready package needs a structural alternative"))
    alternative_ids = {item["alternative_id"] for item in data["alternatives"]}
    for index, alternative in enumerate(data["alternatives"]):
        if alternative["content_fixture_path"] != data["demo"]["fixture_path"] and alternative["content_fixture_sha256"] != fixture_hash:
            errors.append(_error("alternative_content_mismatch", f"$.alternatives[{index}].content_fixture_sha256", "alternative must use semantically identical content"))
        if alternative["content_fixture_sha256"] != fixture_hash:
            errors.append(_error("content_fixture_hash_mismatch", f"$.alternatives[{index}].content_fixture_sha256", "alternative fixture hash differs from primary fixture"))
        if alternative["entrypoint"] == data["demo"]["entrypoint"]:
            errors.append(_error("structural_alternative_missing", f"$.alternatives[{index}].entrypoint", "alternative must have a distinct structural entrypoint"))
        if re.fullmatch(r"(?:a |only |just )?(?:color|colour|palette|hue)(?:[- ]swap)?[.!]?", alternative["structural_delta"], re.I):
            errors.append(_error("color_only_alternative", f"$.alternatives[{index}].structural_delta", "a color swap is not a structural alternative"))
        _link_ids(errors, alternative["expected_artifact_ids"], expected.keys(), f"$.alternatives[{index}].expected_artifact_ids")
    verification = data["verification"]
    _link_ids(errors, verification["expected_artifact_ids"], expected.keys(), "$.verification.expected_artifact_ids")
    for optional_index, optional in enumerate(data["optional_checks"]):
        _link_ids(errors, optional["expected_artifact_ids"], expected.keys(), f"$.optional_checks[{optional_index}].expected_artifact_ids")
        if optional["fallback_check_id"] not in verification_ids:
            errors.append(_error("fallback_check_missing", f"$.optional_checks[{optional_index}].fallback_check_id", "optional fallback must reference a real check"))
        if optional["expected_artifact_ids"] and not optional["unavailable_is_not_pass"]:
            errors.append(_error("optional_false_pass", f"$.optional_checks[{optional_index}]", "unavailable optional checks cannot pass"))
    if data["status"] == "ready" and any(item["blocks_ready"] for item in data["unknowns"]):
        errors.append(_error("unresolved_promoted_to_ready", "$.unknowns", "blocking unresolved evidence prevents ready status"))
    errors.extend(_validate_license(data, package))
    errors.extend(_validate_native(data, package, expected))
    errors.extend(_scan_network_assets(package))
    for markdown, target in _markdown_links(package):
        _require_path(errors, package, target, markdown.relative_to(package).as_posix())
    files = [path.relative_to(package).as_posix() for path in package.rglob("*") if path.is_file()]
    for duplicate in _duplicates(files):
        errors.append(_error("case_insensitive_path_collision", package.name, f"case-folded path collision: {duplicate}"))
    result = {
        "reference_id": data["id"], "atlas_base": data["atlas_base"], "medium": data["medium"],
        "status": data["status"], "data": data, "errors": errors,
        "package_sha256": package_fingerprint(package), "checks": [], "optional_checks": [],
        "state": "fail" if errors else "pass",
    }
    for trace_path in sorted(package.rglob("*.trace.json")):
        trace_errors = validate_trace(json.loads(trace_path.read_text(encoding="utf-8")), data, package, schema)
        trace_errors = [dict(error, trace=trace_path.relative_to(package).as_posix()) for error in trace_errors]
        result["errors"].extend(trace_errors)
    if result["errors"]:
        result["state"] = "fail"
    if run_checks and not errors:
        run_required_verification(result, package, timing_report=timing_report)
        probe_optional_checks(result, package, timing_report=timing_report)
    return result


def _argv(argv, package, scratch):
    expanded = []
    for item in argv:
        if item == "python3":
            expanded.append(sys.executable)
            continue
        value = item.replace("{package}", str(package)).replace("{scratch}", str(scratch)).replace("{python}", sys.executable)
        expanded.append(value)
    return expanded


class GroupExecutor:
    """Bounded subprocess runner with POSIX process-session cleanup.

    On non-POSIX platforms this delegates to subprocess.run and does not claim
    that descendants are cleaned up. Those environments need a separate platform
    adapter for job objects; this class does not invent that guarantee.
    """

    def __init__(self, timing_report=None, cleanup_timeout=1.0):
        self.timing_report = Path(timing_report) if timing_report else None
        self.cleanup_timeout = cleanup_timeout
        self.started_monotonic = None
        self.phase = None
        self.command_argv = None
        if self.timing_report:
            self.timing_report.parent.mkdir(parents=True, exist_ok=True)

    def _record_timing(self, phase, result):
        record = {"phase": phase, "argv": self.command_argv, "result": result,
                  "seconds": round(time.perf_counter() - self.started_monotonic, 5)}
        if self.timing_report:
            with self.timing_report.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")

    @staticmethod
    def members(pgid):
        completed = subprocess.run(
            ["ps", "--no-headers", "--sid", str(pgid), "-o", "pid=,pgid=,stat=,args="],
            capture_output=True, text=True, timeout=3, check=False,
        )
        if completed.returncode != 0 and (completed.stdout.strip() or completed.stderr.strip()):
            raise RuntimeError(f"unable to inspect private process session {pgid}: {completed.stderr}")
        members = []
        for line in completed.stdout.splitlines():
            fields = line.strip().split(None, 3)
            if len(fields) == 4 and int(fields[1]) == pgid:
                members.append({"pid": int(fields[0]), "state": fields[2], "args": fields[3]})
        return members

    @classmethod
    def live_members(cls, pgid):
        # Zombies are not active work and must not cause a cleanup failure.
        return [member for member in cls.members(pgid) if not member["state"].startswith("Z")]

    def _signal_and_wait(self, process, pgid, signum, observer):
        if process.poll() is None:
            try:
                current_pgid = os.getpgid(process.pid)
            except ProcessLookupError:
                current_pgid = None
            if current_pgid is not None and current_pgid != pgid:
                raise RuntimeError(f"refusing to signal unexpected process group {current_pgid} != {pgid}")
        observer({"event": "signal", "signal": signal.Signals(signum).name, "pid": process.pid, "pgid": pgid,
                  "members": self.live_members(pgid)})
        try:
            os.killpg(pgid, signum)
        except ProcessLookupError:
            return True
        deadline = time.monotonic() + self.cleanup_timeout
        while time.monotonic() < deadline:
            if not self.live_members(pgid):
                return True
            time.sleep(0.01)
        return not self.live_members(pgid)

    def _reap(self, process, observer):
        if process.poll() is not None and not self.live_members(process.pid):
            observer({"event": "reaped", "pid": process.pid, "pgid": process.pid,
                      "signals": [], "members": [], "live_before": []})
            return
        terminated = self._signal_and_wait(process, process.pid, signal.SIGTERM, observer) or self._signal_and_wait(process, process.pid, signal.SIGKILL, observer)
        if not terminated:
            raise RuntimeError(f"active processes remain in private session {process.pid}")
        observer({"event": "reaped", "pid": process.pid, "pgid": process.pid,
                  "signals": observer.signals, "members": self.live_members(process.pid),
                  "live_before": observer.live_before})
        if self.live_members(process.pid):
            raise RuntimeError(f"active processes remain in private session {process.pid}")
        try:
            process.wait(timeout=self.cleanup_timeout)
        except subprocess.TimeoutExpired:
            os.kill(process.pid, signal.SIGKILL)
            process.wait(timeout=self.cleanup_timeout)

    def run(self, command, *, timeout, cwd=None, env=None, capture_output=True,
            text=True, check=False, phase="command", observer=None):
        self.command_argv = list(command)
        self.phase = phase
        self.started_monotonic = time.perf_counter()
        if os.name != "posix":
            return subprocess.run(command, cwd=cwd, env=env, capture_output=capture_output,
                                  text=text, timeout=timeout, check=check)
        popen_kwargs = {
            "cwd": cwd, "env": env, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
            "text": text, "start_new_session": True,
        }
        try:
            process = subprocess.Popen(command, **popen_kwargs)
        except OSError as exc:
            self._record_timing(phase, "startup-" + type(exc).__name__)
            raise
        launch = {"event": "start", "pid": process.pid, "pgid": process.pid,
                  "sid": os.getsid(process.pid)}
        if launch["pgid"] != process.pid or launch["sid"] != process.pid:
            os.kill(process.pid, signal.SIGKILL)
            process.wait(timeout=self.cleanup_timeout)
            raise RuntimeError(f"failed to establish private subprocess session: {launch}")

        class Observer:
            def __init__(self):
                self.events = []
                self.signals = []
                self.live_before = []

            def __call__(self, event):
                self.events.append(event)
                if event["event"] == "signal":
                    self.signals.append(event["signal"])
                    self.live_before = event["members"]
                if observer:
                    observer(event)

        group_observer = Observer()
        try:
            group_observer({"event": "started", **{key: value for key, value in launch.items() if key != "event"}})
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired as expired:
                # Reap the group first, then re-raise the original timeout type.
                self._reap(process, group_observer)
                raise
            self._reap(process, group_observer)
            completed = subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)
            if check and completed.returncode:
                raise subprocess.CalledProcessError(completed.returncode, completed.args,
                                                    output=completed.stdout, stderr=completed.stderr)
            timing_result = "completed"
            self._record_timing(phase, completed.returncode)
            return completed
        except (FileNotFoundError, subprocess.TimeoutExpired):
            raise
        except BaseException:
            self._reap(process, group_observer)
            raise
        finally:
            try:
                closed = False
                for stream in (process.stdout, process.stderr):
                    if stream and not stream.closed:
                        stream.close()
                closed = True
            finally:
                self._record_timing(phase, "closed_streams" if closed else "stream_close_failed")


def _run_group_command(command, **kwargs):
    return GroupExecutor(kwargs.pop("timing_report", None), kwargs.pop("cleanup_timeout", 1.0)).run(command, **kwargs)


def _snapshot(root):
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in Path(root).rglob("*") if path.is_file()}


def _undeclared_writes(package, scratch, before, after):
    errors = []
    for key in sorted(set(before) | set(after)):
        if before.get(key) != after.get(key):
            errors.append(_error("undeclared_package_write", key, "verification created, removed or modified package content"))
    for file_hash in _snapshot(scratch).values():
        if not file_hash:
            errors.append(_error("empty_output", str(scratch), "verification produced an empty output file"))
    return errors


def run_required_verification(result, package, timing_report=None):
    data = result["data"]
    verification = data["verification"]
    runs = []
    errors = []
    with tempfile.TemporaryDirectory(prefix="reference-validator-") as temp:
        for run in (1, 2):
            scratch = Path(temp) / f"output-{run}"
            scratch.mkdir()
            work_package = Path(temp) / f"work-{run}" / package.name
            work_package.parent.mkdir()
            shutil.copytree(package, work_package)
            before = _snapshot(work_package)
            working_directory, failure = safe_package_path(work_package, verification["working_directory"])
            if failure:
                errors.append(_error(failure[0], "$.verification.working_directory", failure[1]))
                working_directory = work_package
            command = _argv(verification["command_argv"], work_package, scratch)
            try:
                completed = _run_group_command(
                    command, cwd=working_directory, capture_output=True, text=True,
                    timeout=verification["timeout_seconds"], check=False,
                    env={"PATH": os.environ.get("PATH", ""), "HOME": str(scratch), "LANG": "C.UTF-8"},
                    timing_report=timing_report, phase="required-verification",
                )
                record = {
                    "check_id": verification["check_id"], "run": run, "argv": command,
                    "exit_code": completed.returncode, "stdout": completed.stdout[-4000:],
                    "stderr": completed.stderr[-4000:],
                    "state": "pass" if completed.returncode == 0 else "fail",
                }
                if completed.returncode:
                    errors.append(_error("required_command_failed", f"run-{run}", f"exit {completed.returncode}: {completed.stderr[-500:]}"))
            except subprocess.TimeoutExpired as exc:
                record = {"check_id": verification["check_id"], "run": run, "argv": command, "state": "fail", "timeout": True}
                errors.append(_error("required_command_timeout", f"run-{run}", str(exc)))
            record["working_directory"] = str(working_directory)
            record["output_hashes"] = _snapshot(scratch)
            runs.append(record)
            errors.extend(_undeclared_writes(work_package, scratch, before, _snapshot(work_package)))
        if len(runs) == 2 and all(item["state"] == "pass" for item in runs):
            first = {(key.split("/", 1)[-1] if key.startswith("run-") else key): value for key, value in runs[0]["output_hashes"].items()}
            second = {(key.split("/", 1)[-1] if key.startswith("run-") else key): value for key, value in runs[1]["output_hashes"].items()}
            # A package runner may choose its own run-N nesting; compare the sorted
            # multiset as well as paths to catch nondeterminism without assuming layout.
            if sorted(runs[0]["output_hashes"].values()) != sorted(runs[1]["output_hashes"].values()):
                errors.append(_error("nondeterministic_output", "$.verification", "two required verification runs produced different artifact hashes"))
    result["checks"] = runs
    result["errors"].extend(errors)
    if errors or any(item["state"] != "pass" for item in runs):
        result["state"] = "fail"
    elif data["optional_checks"]:
        result["state"] = "pass_with_unavailable_optional_checks"


def _optional_object_without_duplicate_keys(pairs):
    duplicates = sorted(key for key, count in Counter(key for key, _ in pairs).items() if count > 1)
    if duplicates:
        raise ValueError(f"duplicate JSON keys: {', '.join(duplicates)}")
    return dict(pairs)


def _optional_json_object_failure(document, channel):
    if not isinstance(document, dict):
        return f"{channel}: structured result must be a JSON object, got {type(document).__name__}"
    if "state" not in document and "status" not in document:
        return f"{channel}: structured result lacks the required top-level state/status"
    for field in ("state", "status"):
        if field in document and (type(document[field]) is not str or document[field] != "pass"):
            return f"{channel}: structured {field} is not literal 'pass': {document[field]!r}"
    return None


def _optional_json_stream_failure(text, channel):
    """Each document consumes its span once; log framing is not accepted."""
    decoder = json.JSONDecoder(object_pairs_hook=_optional_object_without_duplicate_keys)
    position = 0
    try:
        while position < len(text):
            document, position = decoder.raw_decode(text, position)
            failure = _optional_json_object_failure(document, channel)
            if failure:
                return failure
            while position < len(text) and text[position].isspace():
                position += 1
            if position < len(text) and text[position] != "{":
                return f"{channel}: trailing text or non-object following structured output"
    except (json.JSONDecodeError, ValueError) as exc:
        return f"{channel}: invalid complete or trailing structured JSON: {exc}"
    return None


def _optional_mixed_json_failure(text, channel):
    """Locate structured payloads without treating ordinary brace logs as JSON."""
    decoder = json.JSONDecoder(object_pairs_hook=_optional_object_without_duplicate_keys)
    saw_text = False
    for line in text.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        inline_failure = _optional_inline_array_failure(candidate, channel)
        if inline_failure:
            return inline_failure
        if "{" in candidate:
            # A quoted JSON key, not an arbitrary brace, marks an object intent.
            marker = re.search(r'\{\s*"(?:[^"\\]|\\.)*"\s*:', candidate)
            if marker:
                try:
                    document, _ = decoder.raw_decode(candidate, marker.start())
                except (json.JSONDecodeError, ValueError) as exc:
                    return f"{channel}: malformed structured object mixed with text: {exc}"
                failure = _optional_json_object_failure(document, channel)
                if failure:
                    return failure
                if saw_text or candidate[:marker.start()].strip():
                    return f"{channel}: text before structured JSON object is not permitted"
                return f"{channel}: trailing text after structured JSON object is not permitted"
        try:
            document = json.loads(candidate, object_pairs_hook=_optional_object_without_duplicate_keys)
        except (json.JSONDecodeError, ValueError):
            # Human logs (including numbers and bracketed Chromium/DBus lines) stay text.
            saw_text = True
            continue
        failure = _optional_json_object_failure(document, channel)
        if failure:
            return failure
        position = "before" if saw_text else "after"
        return f"{channel}: text {position} structured JSON value is not permitted"
    return None


def _optional_inline_array_failure(text, channel):
    """Recognize complete inline JSON arrays without guessing at bracketed logs."""
    decoder = json.JSONDecoder(object_pairs_hook=_optional_object_without_duplicate_keys)
    for line in text.splitlines():
        start = 0
        while True:
            start = line.find("[", start)
            if start < 0:
                break
            try:
                document, end = decoder.raw_decode(line, start)
            except (json.JSONDecodeError, ValueError) as exc:
                # A quoted value gives clear JSON intent, unlike SDK hex/log brackets.
                if line[start + 1:].lstrip().startswith('"'):
                    return f"{channel}: malformed structured array embedded in text: {exc}"
                close = line.find("]", start + 1)
                if close < 0:
                    break
                start = close + 1
                continue
            if isinstance(document, list) and line[end - 1] == "]":
                return _optional_json_object_failure(document, channel)
            start = max(end, start + 1)
    return None


def _optional_fenced_payload_failure(body, channel):
    """A JSON fence is a declaration, never permission for legacy plain text."""
    if body.lstrip().startswith("{"):
        return _optional_json_stream_failure(body, channel)
    try:
        document = json.loads(body, object_pairs_hook=_optional_object_without_duplicate_keys)
    except (json.JSONDecodeError, ValueError) as exc:
        return f"{channel}: fenced result must be complete positive JSON object(s): {exc}"
    return _optional_json_object_failure(document, channel)


def _optional_fenced_report_failure(text, channel):
    """Accept exactly one complete JSON code fence, with no outer prose."""
    fence = "`" * 3
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip().lower() != fence + "json":
        return f"{channel}: unsupported structured markdown fence"
    for index in range(1, len(lines)):
        if lines[index].strip() != fence:
            continue
        if "".join(lines[index + 1:]).strip():
            return f"{channel}: extra text outside a JSON fence"
        body = "".join(lines[1:index]).strip()
        if not body:
            return f"{channel}: JSON fence contains no structured object"
        if body.startswith(fence):
            return f"{channel}: nested or multiple JSON fences are not supported"
        return _optional_fenced_payload_failure(body, channel)
    return f"{channel}: unterminated JSON code fence"


def _optional_stream_failure(stream, channel):
    """Require deliberate structured framing instead of mixed-text fallbacks."""
    text = stream.lstrip()
    if text.startswith(chr(0xFEFF)):
        text = text[1:].lstrip()
        if not text or text.startswith(chr(0xFEFF)):
            return f"{channel}: empty or repeated BOM prefix is not a supported report"
        if not (text.startswith("{") or text.startswith("`" * 3)):
            return f"{channel}: BOM must introduce JSON or an explicit JSON fence, not legacy text"
    if not text.strip():
        return None
    if text.startswith("{"):
        return _optional_json_stream_failure(text.rstrip(), channel)
    if text.startswith("`" * 3):
        return _optional_fenced_report_failure(text, channel)
    try:
        document = json.loads(text, object_pairs_hook=_optional_object_without_duplicate_keys)
    except (json.JSONDecodeError, ValueError):
        # Only actual decoded values become structured evidence. Ordinary SDK logs
        # retain their text protocol; multi-line object candidates reject mixing.
        return _optional_mixed_json_failure(text, channel)
    return _optional_json_object_failure(document, channel)


def _optional_output_failure(stdout, stderr=""):
    """Validate full stdout and stderr separately, not their mixed tails.

    Structured streams contain complete positive JSON objects; existing adapters
    may emit consecutive reports. One complete JSON code fence is allowed, never
    arbitrary prefix/trailing prose, partial fences or mixed log output. One
    leading BOM on structured data is supported. Human-readable adapters retain
    their exit-code/artifact contract. Ordinary stderr warnings are separate from
    a structured stdout result even when no structured result exists in stderr.
    """
    for channel, stream in (("stdout", stdout), ("stderr", stderr)):
        failure = _optional_stream_failure(stream or "", channel)
        if failure:
            return failure
    return None


def probe_optional_checks(result, package, timing_report=None):
    data = result["data"]
    temporary = tempfile.TemporaryDirectory(prefix="reference-optional-")
    result["_optional_temp"] = temporary
    scratch = Path(temporary.name)
    required_state = result["state"]
    for optional in data["optional_checks"]:
        probe = _argv(optional["probe_argv"], package, scratch)
        command = _argv(optional["command_argv"], package, scratch)
        probe_output = ""
        command_timeout = False
        try:
            probed = _run_group_command(probe, cwd=package, capture_output=True, text=True, timeout=15, check=False, timing_report=timing_report, phase="optional-probe")
        except (OSError, subprocess.TimeoutExpired) as exc:
            state, exit_code, output = "unavailable", None, str(exc)
            probe_output = output
        else:
            probe_output = (probed.stdout + probed.stderr)[-1000:]
            if probed.returncode:
                state, exit_code, output = "unavailable", probed.returncode, probe_output
            else:
                try:
                    run = _run_group_command(command, cwd=package, capture_output=True, text=True, timeout=45, check=False, timing_report=timing_report, phase="optional-command")
                except subprocess.TimeoutExpired as exc:
                    state, exit_code, output = "fail", None, str(exc)
                    command_timeout = True
                except OSError as exc:
                    state, exit_code, output = "fail", None, f"optional command error after successful probe: {exc}"
                else:
                    output, exit_code = (run.stdout + run.stderr)[-1000:], run.returncode
                    state = "pass" if run.returncode == 0 else "fail"
                    if run.returncode == 0 and re.search(r"(?:ERR_[A-Z_]+|Page load failed|Traceback \(most recent call last\))", output):
                        state = "fail"
                        output += " command reported a runtime/load failure despite exit zero"
                    structured_failure = _optional_output_failure(run.stdout, run.stderr) if run.returncode == 0 else None
                    if structured_failure:
                        state = "fail"
                        output += " " + structured_failure
                    if run.returncode == 0:
                        for argument in command:
                            if argument.startswith("--screenshot="):
                                capture = Path(argument.split("=", 1)[1])
                                if not capture.is_file() or capture.stat().st_size == 0:
                                    state = "fail"
                                    output += f" missing or empty screenshot output {capture}"
                        for expected_id in optional["expected_artifact_ids"]:
                            expected = next(item for item in data["expected"] if item["expected_id"] == expected_id)
                            if not (package / expected["path"]).exists():
                                state = "fail"
                                output += f" missing expected optional artifact {expected_id}"
        record = {
            "check_id": optional["check_id"], "state": state, "runtime": optional["runtime"],
            "probe_argv": probe, "command_argv": command, "exit_code": exit_code,
            "probe_output": probe_output,
            "output": output, "fallback_check_id": optional["fallback_check_id"],
            "output_hashes": _snapshot(scratch),
            "unavailable_is_not_pass": True,
        }
        if command_timeout:
            record["timeout"] = True
        result["optional_checks"].append(record)
        if state == "fail":
            result["errors"].append(_error("optional_check_failed", optional["check_id"], output))
            result["state"] = "fail"
    if result["state"] != "fail":
        if all(item["state"] == "pass" for item in result["optional_checks"]):
            result["state"] = "pass"
        elif required_state != "fail":
            result["state"] = "pass_with_unavailable_optional_checks"
    temporary.cleanup()
    result.pop("_optional_temp", None)


def validate_trace(trace, data, package, schema=None):
    package = Path(package).resolve()
    if schema is None:
        schema = json.loads((Path(__file__).resolve().parents[1] / "references/executable/schema.json").read_text(encoding="utf-8"))
    trace_schema = schema["$defs"]["referenceTransferTrace"]
    errors = validate_against_schema(trace, trace_schema, schema)
    if errors:
        return errors
    if trace["reference_id"] != data["id"] or trace["reference_schema_version"] != data["schema_version"]:
        errors.append(_error("trace_reference_mismatch", "$.reference_id", "trace does not identify the package/schema actually opened"))
    fingerprint = package_fingerprint(package)
    if trace["reference_package_sha256"] != fingerprint:
        errors.append(_error("trace_package_hash_mismatch", "$.reference_package_sha256", "trace does not pin the inspected package input bytes"))
    if data["id"] not in trace["route"]["selected_reference_ids"]:
        errors.append(_error("trace_reference_not_selected", "$.route.selected_reference_ids", "trace lacks a causal selection of this reference"))
    if trace["route"]["medium"] != data["medium"] or trace["route"]["design_problem"] not in data["design_problems"]:
        errors.append(_error("trace_route_mismatch", "$.route", "route must be problem first and match the package medium"))
    evidence = {item["evidence_id"]: item for item in trace["evidence"]}
    package_evidence = {item["evidence_id"]: item for item in data["evidence"]}
    source_ids = {item["source_id"] for item in data["sources"]}
    for index, item in enumerate(trace["evidence"]):
        original = package_evidence.get(item["evidence_id"])
        if not original:
            errors.append(_error("trace_evidence_missing", f"$.evidence[{index}]", "trace evidence must join package evidence"))
            continue
        if item["label"] != original["label"] or item["source_id"] not in original["source_ids"] or item["source_id"] not in source_ids:
            errors.append(_error("trace_evidence_mismatch", f"$.evidence[{index}]", "evidence label/source differs from inspected package"))
        _require_path(errors, package, item["package_locator"], f"$.evidence[{index}].package_locator")
        if item["label"] == "unresolved":
            errors.append(_error("trace_unresolved_transfer", f"$.evidence[{index}]", "unresolved evidence cannot justify a claimed transfer"))
        if item["label"] == "observed" and item["artifact_sha256"] != original["artifact_sha256"]:
            errors.append(_error("trace_artifact_hash_mismatch", f"$.evidence[{index}].artifact_sha256", "observed trace hash differs from package observation"))
    observations = {item["observation_id"]: item for item in trace["observations"]}
    for index, observation in enumerate(trace["observations"]):
        _link_ids(errors, observation["evidence_ids"], evidence.keys(), f"$.observations[{index}].evidence_ids")
        _require_path(errors, package, observation["locator"], f"$.observations[{index}].locator")
        if len(observation["evidence_ids"]) > 1:
            times = [evidence[item]["opened_at"] for item in observation["evidence_ids"] if item in evidence]
            if times and trace["created_at"] < min(times):
                errors.append(_error("retrospective_evidence", f"$.observations[{index}]", "trace predates the evidence it claims to use"))
    decisions = {item["decision_id"]: item for item in trace["decisions"]}
    terms = {item["term"] for item in data["terminology"]}
    for index, decision in enumerate(trace["decisions"]):
        _link_ids(errors, decision["observation_ids"], observations.keys(), f"$.decisions[{index}].observation_ids")
        _link_ids(errors, decision["terminology_terms"], terms, f"$.decisions[{index}].terminology_terms")
        _require_path(errors, package, decision["output_locator"], f"$.decisions[{index}].output_locator")
    alternatives = {item["alternative_id"]: item for item in data["alternatives"]}
    used_alternatives = set()
    for index, alternative in enumerate(trace["same_content_alternatives"]):
        original = alternatives.get(alternative["alternative_id"])
        if not original:
            errors.append(_error("trace_alternative_missing", f"$.same_content_alternatives[{index}]", "unknown alternative"))
            continue
        used_alternatives.add(alternative["alternative_id"])
        _link_ids(errors, alternative["decision_ids"], decisions.keys(), f"$.same_content_alternatives[{index}].decision_ids")
        if alternative["content_fixture_sha256"] != data["demo"]["content_fixture_sha256"] or alternative["content_fixture_path"] != data["demo"]["fixture_path"]:
            errors.append(_error("trace_same_content_mismatch", f"$.same_content_alternatives[{index}]", "compared alternative must preserve fixture identity and content"))
        if alternative["structural_delta"] != original["structural_delta"]:
            errors.append(_error("trace_structural_delta_mismatch", f"$.same_content_alternatives[{index}]", "structural comparison differs from the package declaration"))
        _require_path(errors, package, alternative["output_locator"], f"$.same_content_alternatives[{index}].output_locator")
    for index, critique in enumerate(trace["render_critiques"]):
        _link_ids(errors, critique["decision_ids"], decisions.keys(), f"$.render_critiques[{index}].decision_ids")
        _link_ids(errors, critique["alternative_ids"], alternatives.keys(), f"$.render_critiques[{index}].alternative_ids")
        if critique["status"] == "inspected" and not critique["capture_manifest_id"]:
            errors.append(_error("render_false_pass", f"$.render_critiques[{index}]", "inspected render critique requires an actual capture manifest"))
        if critique["status"] in ("unavailable", "failed") and critique["capture_manifest_id"]:
            errors.append(_error("render_unavailable_contradiction", f"$.render_critiques[{index}]", "unavailable/failed capture cannot be identified as inspected evidence"))
    if trace["verification"]["core_check_id"] != data["verification"]["check_id"]:
        errors.append(_error("trace_check_mismatch", "$.verification.core_check_id", "trace joins a different core check"))
    if trace["verification"]["core_state"] != "pass":
        errors.append(_error("trace_core_not_passed", "$.verification.core_state", "selected reference requires its core check"))
    if trace["verification"]["render_status"] == "inspected" and not any(item["status"] == "inspected" and item["capture_manifest_id"] for item in trace["render_critiques"]):
        errors.append(_error("render_false_pass", "$.verification.render_status", "render pass lacks capture-backed critique"))
    if not (evidence and observations and decisions and used_alternatives and trace["render_critiques"]):
        errors.append(_error("trace_chain_incomplete", "$", "trace needs evidence → observation → decision → structural alternative → critique"))
    return errors


def _coverage(references, exact_initial=False):
    ready = [item for item in references if item.get("status") == "ready" and not item.get("errors") and item.get("checks", [None]) != [] and all(check["state"] == "pass" for check in item.get("checks", []))]
    ids = [item["reference_id"] for item in ready]
    by_base = Counter(item["atlas_base"] for item in ready)
    by_medium = Counter(item["medium"] for item in ready)
    errors = []
    duplicates = _duplicates([item["reference_id"] for item in references])
    for duplicate in duplicates:
        errors.append(_error("duplicate_id", "$.references", f"duplicate case-folded package ID {duplicate}"))
    minimum = 12
    if (len(ids) != minimum if exact_initial else len(ids) < minimum):
        errors.append(_error("invalid_ready_total", "$.coverage.ready", f"ready count {len(ids)} does not satisfy {'exactly' if exact_initial else 'at least'} {minimum}"))
    for base in BASES:
        target = 2
        if (by_base[base] != target if exact_initial else by_base[base] < target):
            errors.append(_error("incomplete_base_coverage", "$.coverage.by_base", f"{base}: {by_base[base]} ready (target {'exactly' if exact_initial else 'at least'} {target})"))
    for medium in MEDIA:
        target = 4
        if (by_medium[medium] != target if exact_initial else by_medium[medium] < target):
            errors.append(_error("incomplete_medium_coverage", "$.coverage.by_medium", f"{medium}: {by_medium[medium]} ready (target {'exactly' if exact_initial else 'at least'} {target})"))
    for required_id in INITIAL_IDS if exact_initial else ("swiss-availability", "swiss-measure", *NATIVE_IDS):
        if required_id not in ids:
            errors.append(_error("required_reference_missing", "$.coverage.ids", f"required ready ID {required_id} is absent or invalid"))
    if exact_initial and set(ids) != set(INITIAL_IDS):
        errors.append(_error("initial_corpus_mismatch", "$.coverage.ids", "initial corpus must be exactly the frozen twelve IDs"))
    native_pairs = [item["reference_id"] for item in ready if item["reference_id"] in NATIVE_IDS and item["data"].get("native_shell") and item["data"].get("headless_core")]
    if set(native_pairs) != set(NATIVE_IDS):
        errors.append(_error("native_shell_missing", "$.coverage.native_pairs", f"only {len(native_pairs)}/4 required native-shell/headless pairs are valid"))
    return {
        "mode": "initial-corpus" if exact_initial else "architecture-minimum",
        "state": "pass" if not errors else "fail", "ready": len(ids),
        "ready_ids": sorted(ids), "by_base": {key: by_base[key] for key in BASES},
        "by_medium": {key: by_medium[key] for key in MEDIA},
        "native_shell_headless_pairs": sorted(native_pairs), "duplicate_ids": duplicates,
        "errors": errors,
    }


def validate_coverage(references, exact_initial=False):
    """Public coverage API used by --complete and T340's exact initial fixture."""
    return _coverage(references, exact_initial)


def _route_errors(references):
    errors = []
    known = {item["reference_id"] for item in references}
    for item in references:
        if "data" not in item:
            continue
        route = item["data"].get("route", {})
        for field in ("complements", "conflicts"):
            for ref in route.get(field, []):
                if ref not in known:
                    errors.append(_error("route_reference_missing", item["reference_id"], f"unknown {field} route {ref}"))
                if ref == item["reference_id"]:
                    errors.append(_error("route_self_reference", item["reference_id"], f"self {field} route is invalid"))
        if set(route.get("complements", [])) & set(route.get("conflicts", [])):
            errors.append(_error("route_contradiction", item["reference_id"], "complements and conflicts overlap"))
    return errors


def validate_root(root, complete=False, exact_initial=False, run_checks=True, schema_path=None, isolation_mechanism=None, isolation_command=None, network_sentinel=False, network_reference_fd=None, timing_report=None):
    root = Path(root).resolve()
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8")) if schema_path else json.loads((root / "schema.json").read_text(encoding="utf-8"))
    packages = sorted({path.parent for path in root.rglob("reference.json") if not any(part.startswith(".") for part in path.relative_to(root).parts)}, key=lambda p: p.as_posix())
    references = [validate_package(package, schema, root, run_checks=run_checks, timing_report=timing_report) for package in packages]
    deduped = []
    for package, item in zip(packages, references):
        item["package_path"] = package.relative_to(root).as_posix()
        public = {key: value for key, value in item.items() if key not in ("data", "_optional_temp", "errors")}
        public["errors"] = item["errors"]
        deduped.append(public)
    global_errors = _route_errors(references)
    namespace = observe_network_namespace(network_reference_fd) if network_sentinel else {
        "kind": "unknown", "status": "not_checked", "verified": False,
    }
    report = {
        "validator_version": VALIDATOR_VERSION, "root": str(root),
        "runtime": {"python": platform.python_version(), "platform": platform.platform()},
        "references": deduped, "errors": global_errors,
        "network_isolation": namespace,
        "offline_proof": "not_proven",
    }
    if isolation_mechanism or isolation_command:
        report["isolation_annotations_not_evidence"] = {
            "mechanism": isolation_mechanism, "command": isolation_command,
            "note": "Caller annotations are never used to establish isolation or offline proof.",
        }
    if complete:
        report["coverage"] = _coverage(references, exact_initial=False)
        report["initial_corpus"] = _coverage(references, exact_initial=True) if exact_initial else None
    if network_sentinel:
        record = run_network_sentinel(namespace_observation=namespace, timing_report=timing_report)
        report["sentinel_results"] = [record]
        report["offline_proof"] = "proven" if record["result"] == "pass" and namespace["verified"] else "failed"
    failed = bool(global_errors or any(item["state"] == "fail" for item in references))
    if complete:
        failed = failed or report["coverage"]["state"] == "fail" or (exact_initial and report["initial_corpus"]["state"] == "fail")
    if network_sentinel:
        failed = failed or report["offline_proof"] != "proven"
    report["state"] = "fail" if failed else "pass"
    # Full internal records are needed by coverage callers; the CLI removes data only
    # after this function returns so reports never duplicate large reference metadata.
    report["_internal_references"] = references
    return report


NETWORK_DENIAL_ERRNOS = frozenset({
    errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM,
})


def observe_network_namespace(reference_fd=None):
    """Compare live namespace handles; an inherited external FD is mandatory evidence."""
    observation = {
        "kind": "linux-network-namespace", "status": "unverified", "verified": False,
        "current": None, "external_reference": None, "distinct_from_reference": False,
    }
    if not sys.platform.startswith("linux"):
        observation.update(kind="unsupported-os", status="unavailable", error={"type": "unsupported_os"})
        return observation
    if reference_fd is None:
        observation["error"] = {"type": "external_namespace_handle_required"}
        return observation
    try:
        current_path = "/proc/self/ns/net"
        reference_path = f"/proc/self/fd/{reference_fd}"
        current_stat = os.stat(current_path)
        reference_stat_from_path = os.stat(reference_path)
        reference_stat = os.fstat(reference_fd)
        if (reference_stat.st_dev, reference_stat.st_ino) != (reference_stat_from_path.st_dev, reference_stat_from_path.st_ino):
            raise OSError("namespace path and inherited descriptor differ")
        current = os.readlink(current_path)
        external = os.readlink(reference_path)
        if not current.startswith("net:[") or not external.startswith("net:["):
            raise OSError("procfs handles are not network namespaces")
        distinct = (current_stat.st_dev, current_stat.st_ino) != (reference_stat.st_dev, reference_stat.st_ino)
        observation.update({
            "status": "verified" if distinct else "unverified",
            "verified": distinct,
            "current": current,
            "external_reference": external,
            "current_device_inode": [current_stat.st_dev, current_stat.st_ino],
            "reference_device_inode": [reference_stat.st_dev, reference_stat.st_ino],
            "distinct_from_reference": distinct,
            "monitor": "os.stat/fstat and os.readlink on current namespace and inherited external namespace descriptor",
        })
    except OSError as exc:
        observation["error"] = {"type": type(exc).__name__, "errno": exc.errno}
    return observation


def _network_sentinel_source(target):
    # A numeric HTTP endpoint avoids DNS and every proxy/environment variable. The
    # machine protocol, not stderr prose, distinguishes denial from unrelated faults.
    return r'''import errno, http.client, ipaddress, json, socket, sys
from urllib.parse import urlsplit
TARGET = ''' + repr(target) + r'''
PROTOCOL = "helix-network-sentinel/v1"

def emit(outcome, code, network):
    print(json.dumps({"protocol": PROTOCOL, "network": network, "outcome": outcome}, sort_keys=True))
    raise SystemExit(code)

try:
    parsed = urlsplit(TARGET)
    host = parsed.hostname
    address = ipaddress.ip_address(host)
    if parsed.scheme != "http" or parsed.username or parsed.password:
        raise ValueError("only direct numeric HTTP is permitted")
    port = parsed.port or 80
    network = {"kind": "ipv" + str(address.version), "transport": "http-over-tcp", "host": str(address), "port": port, "dns_used": False, "url": TARGET}
except (ValueError, TypeError) as exc:
    emit({"type": "invalid_target", "exception_type": type(exc).__name__}, 43, {"dns_used": False, "url": TARGET})

try:
    connection = http.client.HTTPConnection(str(address), port, timeout=3)
    connection.request("GET", parsed.path or "/", headers={"Connection": "close"})
    response = connection.getresponse()
    body = response.read(64)
    emit({"type": "http_response", "http_status": response.status, "bytes_read": len(body)}, 0, network)
except socket.timeout as exc:
    emit({"type": "timeout", "exception_type": type(exc).__name__}, 44, network)
except OSError as exc:
    outcome = {"type": "network_denied" if exc.errno in {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM} else "os_error", "exception_type": type(exc).__name__, "errno": exc.errno}
    emit(outcome, 41 if outcome["type"] == "network_denied" else 42, network)
except Exception as exc:
    emit({"type": "unexpected_error", "exception_type": type(exc).__name__}, 42, network)
'''


def run_network_sentinel(argv=None, target="http://192.0.2.1/", isolation_mechanism=None, isolation_command=None, namespace_observation=None, timing_report=None):
    namespace = namespace_observation if namespace_observation is not None else observe_network_namespace()
    if argv is None:
        argv = [sys.executable, "-c", _network_sentinel_source(target)]
    argv = [sys.executable if item == "python3" else item for item in argv]
    record = {
        "check_id": "network-sentinel-expected-failure", "target": target,
        "expect_network_failure": True, "argv": argv, "exit_status": None,
        "denial_verified": False, "result": "fail",
        "isolation_monitor_evidence": namespace,
        "outcome": {"type": "not_run"},
    }
    try:
        completed = _run_group_command(argv, capture_output=True, text=True, timeout=8, check=False, env={"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "LANG": "C.UTF-8"}, timing_report=timing_report, phase="network-sentinel")
        record["exit_status"] = completed.returncode
        record["stderr"] = completed.stderr[-1000:]
        try:
            payload = json.loads(completed.stdout)
        except (json.JSONDecodeError, TypeError):
            record["outcome"] = {"type": "protocol_error"}
            return record
        if not isinstance(payload, dict) or payload.get("protocol") != "helix-network-sentinel/v1":
            record["outcome"] = {"type": "protocol_error"}
            return record
        network = payload.get("network")
        outcome = payload.get("outcome")
        record["network"] = network
        record["outcome"] = outcome
        structurally_valid = (
            isinstance(network, dict) and network.get("url") == target
            and network.get("kind") in ("ipv4", "ipv6")
            and network.get("transport") == "http-over-tcp"
            and network.get("dns_used") is False
            and isinstance(outcome, dict)
        )
        denial = (
            structurally_valid and completed.returncode == 41
            and outcome.get("type") == "network_denied"
            and outcome.get("exception_type") == "OSError"
            and outcome.get("errno") in NETWORK_DENIAL_ERRNOS
        )
        record["denial_verified"] = denial
        record["result"] = "pass" if denial and namespace.get("verified") is True else "fail"
    except subprocess.TimeoutExpired:
        record["outcome"] = {"type": "parent_timeout"}
    except OSError as exc:
        record["outcome"] = {"type": "runner_error", "exception_type": type(exc).__name__, "errno": exc.errno}
    return record


def render_index(references):
    ready = sorted((item for item in references if item["status"] == "ready" and item["state"] != "fail" and item.get("checks") and all(check["state"] == "pass" for check in item["checks"])), key=lambda item: item["reference_id"])
    lines = [
        "# Executable design references", "",
        "Generated only by explicit request. Route by design problem, then primary medium; preserve every exclusion and same-content comparison.", "",
        "| Reference | Atlas base | Medium | Problem | Route when | Demo | Verification |", "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in ready:
        data = item["data"]
        package = item.get("package_path", data["id"])
        route = data["route"]["when"].replace("|", "\\|")
        problems = ", ".join(data["design_problems"])
        lines.append(f"| `{data['id']}` | {data['atlas_base']} | {data['medium']} | {problems} | {route} | [{data['demo']['entrypoint']}]({package}/{data['demo']['entrypoint']}) | {data['verification']['check_id']} |")
    if not ready:
        lines.append("| _No ready references_ | — | — | — | Use a justified no-reference fallback. | — | — |")
    lines.extend(["", "Only `ready` packages that pass required checks are listed. Optional render/native execution unavailability remains recorded in the validation report; it is not a visual-quality pass.", ""])
    return "\n".join(lines)


def generate_index(root, references=None, output_path=None, write=False):
    """Render an index; only explicit write=True (or CLI --generate-index) writes INDEX.md."""
    root = Path(root).resolve()
    if references is None:
        report = validate_root(root, run_checks=True)
        references = report["_internal_references"]
    content = render_index(references)
    if write:
        destination = Path(output_path) if output_path else root / "INDEX.md"
        if destination.resolve() != (root / "INDEX.md").resolve():
            raise ValueError("T340 may only generate the canonical executable/INDEX.md")
        destination.write_text(content, encoding="utf-8")
    return content


def _public_report(report):
    return {key: value for key, value in report.items() if not key.startswith("_")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--schema", type=Path)
    parser.add_argument("--complete", action="store_true", help="require the forward-compatible >=12 architecture gate")
    parser.add_argument("--initial-corpus", action="store_true", help="with --complete, additionally require exactly the frozen twelve IDs and 2/base, 4/medium")
    parser.add_argument("--report", type=Path, help="write a machine-readable JSON report")
    parser.add_argument("--generate-index", action="store_true", help="T340-only explicit INDEX.md write; never implied by validation")
    parser.add_argument("--validate-trace", type=Path, help="validate a standalone trace against --root's single package")
    parser.add_argument("--skip-run", action="store_true", help="structural-only diagnostics; cannot pass --complete")
    parser.add_argument("--isolation-mechanism")
    parser.add_argument("--isolation-command")
    parser.add_argument("--network-sentinel", action="store_true", help="run structured direct-IP denial sentinel; required for offline_proof=proven")
    parser.add_argument("--network-reference-fd", type=int, help="inherited OS descriptor for the pre-isolation network namespace; required with --network-sentinel")
    parser.add_argument("--timing-report", type=Path, help="optional external JSONL diagnostic timing log; validation report fields stay unchanged")
    args = parser.parse_args(argv)
    if args.timing_report:
        args.timing_report.parent.mkdir(parents=True, exist_ok=True)
    if args.generate_index:
        report = validate_root(args.root, run_checks=False, timing_report=args.timing_report)
        if not args.skip_run and report["state"] == "pass":
            report = validate_root(args.root, run_checks=True, timing_report=args.timing_report)
        failed = report["state"] == "fail"
        if not failed:
            generate_index(args.root, report["_internal_references"], write=True)
            print(f"Wrote {args.root.resolve() / 'INDEX.md'} by explicit invocation")
    else:
        report = validate_root(
            args.root, complete=args.complete, exact_initial=args.initial_corpus,
            run_checks=not args.skip_run and not args.validate_trace,
            schema_path=args.schema, isolation_mechanism=args.isolation_mechanism,
            isolation_command=args.isolation_command, network_sentinel=args.network_sentinel,
            network_reference_fd=args.network_reference_fd, timing_report=args.timing_report,
        )
    failed = report["state"] == "fail"
    if args.validate_trace:
        packages = list(args.root.rglob("reference.json"))
        if len(packages) != 1:
            parser.error("--validate-trace requires a root containing exactly one package")
        data = json.loads(packages[0].read_text(encoding="utf-8"))
        trace = json.loads(args.validate_trace.read_text(encoding="utf-8"))
        errors = validate_trace(trace, data, packages[0].parent)
        report["trace"] = {"path": str(args.validate_trace), "errors": errors}
        failed = failed or bool(errors)
    report["state"] = "fail" if failed else report["state"]
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(_public_report(report), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "state": report["state"], "references": len(report["references"]),
        "errors": sum(len(item["errors"]) for item in report["references"]) + len(report["errors"]),
        "offline_proof": report.get("offline_proof"),
    }
    if "coverage" in report:
        summary["coverage"] = report["coverage"]["state"]
        summary["ready"] = report["coverage"]["ready"]
    print(json.dumps(summary, sort_keys=True))
    if failed and not args.report:
        for error in report["errors"]:
            print(f"ERROR {error['code']}: {error['message']}", file=sys.stderr)
        for item in report["references"]:
            for error in item["errors"]:
                print(f"ERROR {item['reference_id']} {error['code']}: {error['message']}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
