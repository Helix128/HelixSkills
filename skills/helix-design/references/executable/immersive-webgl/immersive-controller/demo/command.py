#!/usr/bin/env python3
"""Command-driven inspection of the same events used by the persistent Tk controller."""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import core


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=HERE / "fixture.json")
    parser.add_argument("--input", type=Path, default=HERE / "inspection-trace.json")
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args(argv)
    fixture = core.load_fixture(args.fixture)
    events = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(events, list) or not events:
        raise core.ControllerContractError("inspection trace must be a nonempty event array")
    report = core.inspection_report(fixture, events)
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "alternative.json").write_text(core.canonical_json(report), encoding="utf-8")
    final = report["trace"][-1]["state"]
    (args.output_root / "reduced.svg").write_text(core.reduced_svg(fixture, final["view"], final["quality"], final["camera"]), encoding="utf-8")


if __name__ == "__main__":
    main()
