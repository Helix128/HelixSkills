#!/usr/bin/env python3
"""Deterministic, standard-library-only availability state model."""

import argparse
import hashlib
import json
from pathlib import Path

GENERATOR = "helix-swiss-availability-core"
VERSION = "1.0.0"


def load_fixture(path):
    raw = Path(path).read_bytes()
    fixture = json.loads(raw.decode("utf-8"))
    return fixture, hashlib.sha256(raw).hexdigest()


def _groups(fixture, layout):
    slots = fixture["slots"]
    if layout == "row":
        keys = sorted({slot["time"] for slot in slots})
        return [
            {
                "group_id": "time-" + key.replace(":", ""),
                "label": key,
                "slot_ids": [
                    slot["slot_id"]
                    for date in (day["date"] for day in fixture["days"])
                    for slot in slots
                    if slot["time"] == key and slot["date"] == date
                ],
            }
            for key in keys
        ]
    if layout == "day":
        return [
            {
                "group_id": "day-" + day["date"],
                "label": day["label"],
                "slot_ids": [
                    slot["slot_id"]
                    for slot in sorted(slots, key=lambda item: item["time"])
                    if slot["date"] == day["date"]
                ],
            }
            for day in fixture["days"]
        ]
    raise ValueError("layout must be 'row' or 'day'")


def build_result(fixture, fixture_sha256, layout):
    by_id = {slot["slot_id"]: slot for slot in fixture["slots"]}
    days = {day["date"]: day["label"] for day in fixture["days"]}
    groups = _groups(fixture, layout)
    focus_order = [slot_id for group in groups for slot_id in group["slot_ids"]]
    selected_id = "mon-0900-brake"
    blocked_id = "mon-1000-gear"
    selected = by_id[selected_id]
    blocked = by_id[blocked_id]
    events = [
        {
            "action": "select",
            "slot_id": selected_id,
            "result": "selected",
            "announcement": (
                f"Selected {days[selected['date']]} at {selected['time']}: "
                f"{selected['service']}, {selected['bench']}."
            ),
        },
        {
            "action": "select",
            "slot_id": blocked_id,
            "result": "collision",
            "announcement": (
                f"{days[blocked['date']]} at {blocked['time']} is unavailable: "
                f"{blocked['reason']}. {days[selected['date']]} at "
                f"{selected['time']} remains selected."
            ),
        },
    ]
    states = []
    for slot_id in focus_order:
        slot = by_id[slot_id]
        is_selected = slot_id == selected_id
        states.append(
            {
                "slot_id": slot_id,
                "date": slot["date"],
                "time": slot["time"],
                "service": slot["service"],
                "bench": slot["bench"],
                "availability": slot["availability"],
                "availability_text": (
                    "Available" if slot["availability"] == "available" else slot["reason"]
                ),
                "aria_selected": is_selected,
                "selected": is_selected,
                "disabled": slot["availability"] != "available",
            }
        )
    return {
        "artifact_type": "availability-state",
        "generator": GENERATOR,
        "generator_version": VERSION,
        "seed": None,
        "fixture_id": fixture["fixture_id"],
        "content_fixture_sha256": fixture_sha256,
        "layout": layout,
        "groups": groups,
        "focus_order": focus_order,
        "selected_slot_id": selected_id,
        "focus_slot_id": selected_id,
        "states": states,
        "events": events,
        "status_text": events[-1]["announcement"],
        "structural_comparison": (
            "Time-led rows compare equal times across dates."
            if layout == "row"
            else "Date-led sections group each day's chronological options."
        ),
    }


def main(argv=None):
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=here / "fixture.json")
    parser.add_argument("--layout", choices=("row", "day"), default="row")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    fixture, digest = load_fixture(args.fixture)
    result = build_result(fixture, digest, args.layout)
    encoded = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(encoded)
    else:
        print(encoded.decode("utf-8"), end="")


if __name__ == "__main__":
    main()
