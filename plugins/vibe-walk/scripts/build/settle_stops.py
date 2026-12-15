"""
settle_stops.py — write the tour's final stop list into build-plan.json.

Usage: python settle_stops.py <path to .vibe-walk/build-plan.json>

Runs before the anchor pass edits any source file, for two reasons: a plan that
asks for a tour library this version cannot generate has to stop here, and the
anchor pass has to touch only the components the tour visits.

Adds `tour_stops` to the plan and changes nothing else. Prints the stops in tour
order and any warnings.

Exit codes: 0 settled · 1 the plan cannot be read or has no stops ·
2 unsupported substrate.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build.emit_tour_module import UnsupportedSubstrateError, resolve_stops  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: settle_stops.py <build-plan.json>", file=sys.stderr)
        return 1
    plan_path = Path(argv[0])
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        resolved = resolve_stops(plan)
    except UnsupportedSubstrateError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"cannot read the build plan at {plan_path}: {exc}", file=sys.stderr)
        return 1
    if not resolved["stops"]:
        print("the build plan has no stops: ranked_shortlist is empty", file=sys.stderr)
        return 1

    plan["tour_stops"] = resolved["stops"]
    tmp = plan_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(plan_path)

    for i, stop in enumerate(resolved["stops"], 1):
        print(f"{i}. {stop.get('name', stop['anchor'])}  data-tour=\"{stop['anchor']}\"  {stop.get('file', '')}")
    for warning in resolved["warnings"]:
        print(f"note: {warning}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
