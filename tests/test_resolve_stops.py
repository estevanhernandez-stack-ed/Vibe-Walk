"""
The tour's stop list, settled once and shared by the anchor pass, the tour
module and the analytics adapter.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from build.emit_analytics import emit_analytics
from build.emit_tour_module import UnsupportedSubstrateError, emit_module, resolve_stops


SETTLE = Path(__file__).parent.parent / "plugins" / "vibe-walk" / "scripts" / "build" / "settle_stops.py"


def _plan(n: int, aha: int = 0, **extra) -> dict:
    """A plan shaped the way discover writes one: no rank, no anchor."""
    return {
        "substrate": "driver.js",
        "app_path": "/projects/app",
        "audience": "b2c",
        "ranked_shortlist": [{"name": f"Panel{i}", "file": f"src/Panel{i}.tsx"} for i in range(n)],
        "aha_moment": {"surface": f"Panel{aha}", "reason": "first value"},
        **extra,
    }


def _names(plan: dict) -> list[str]:
    return [s["name"] for s in resolve_stops(plan)["stops"]]


def _emitted_anchors(plan: dict) -> list[str]:
    return re.findall(r'\[data-tour="([^"]+)"\]', emit_module(plan)["files"]["spotlightSteps.ts"])


def _total_steps(plan: dict) -> int:
    return int(re.search(r"TOTAL_STEPS = (\d+)", emit_analytics(plan)["files"]["tourAnalytics.ts"])[1])


@pytest.mark.parametrize("n", [1, 3, 4, 5, 6, 7, 8, 12])
@pytest.mark.parametrize("aha_at", ["first", "last"])
def test_the_aha_moment_survives_the_cap(n, aha_at):
    aha = 0 if aha_at == "first" else n - 1
    names = _names(_plan(n, aha))
    assert f"Panel{aha}" in names
    assert len(names) == min(n, 5)


def test_the_cap_keeps_the_highest_ranked_stops():
    assert sorted(_names(_plan(8))) == [f"Panel{i}" for i in range(5)]


@pytest.mark.parametrize("n", [3, 5, 8, 12])
def test_analytics_counts_the_steps_the_tour_has(n):
    plan = _plan(n)
    assert _total_steps(plan) == len(_emitted_anchors(plan)) == min(n, 5)


def test_a_stop_without_an_anchor_gets_its_kebab_name():
    plan = _plan(1)
    plan["ranked_shortlist"] = [
        {"name": "SavedChartsSidebar"}, {"name": "AI Chat_panel"}, {"name": "HTMLPreview"},
    ]
    assert _emitted_anchors(plan) == ["saved-charts-sidebar", "ai-chat-panel", "html-preview"]


# --- past 5 steps ----------------------------------------------------------

def test_an_approved_count_lets_a_longer_tour_through_with_a_warning():
    resolved = resolve_stops(_plan(7, step_cap_approved=7))
    assert len(resolved["stops"]) == 7
    assert "on your approval" in resolved["warnings"][0]


def test_the_approval_covers_that_count_and_no_more():
    assert len(_names(_plan(10, step_cap_approved=7))) == 7


@pytest.mark.parametrize("value", [True, "7", 3, 0, -1, None, 7.5])
def test_anything_but_a_whole_number_above_5_is_not_an_approval(value):
    assert len(_names(_plan(8, step_cap_approved=value))) == 5


# --- tour library ----------------------------------------------------------

@pytest.mark.parametrize("substrate", ["react-joyride", "reactour", "nextstep.js", "untourable"])
@pytest.mark.parametrize("emit", [emit_module, emit_analytics])
def test_a_library_with_no_emitter_stops_the_build(emit, substrate):
    with pytest.raises(UnsupportedSubstrateError, match=re.escape(substrate)):
        emit(_plan(4, substrate=substrate))


# --- settle_stops.py -------------------------------------------------------

def _settle(tmp_path, plan):
    path = tmp_path / "build-plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    # cwd is the user's project in a real run, never the plugin.
    done = subprocess.run([sys.executable, str(SETTLE), str(path)], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    return done, json.loads(path.read_text(encoding="utf-8"))


def test_settling_writes_the_stops_the_module_emits_and_nothing_else(tmp_path):
    plan = _plan(9)
    done, after = _settle(tmp_path, plan)
    assert done.returncode == 0, done.stderr
    assert [s["anchor"] for s in after["tour_stops"]] == _emitted_anchors(plan) == _emitted_anchors(after)
    after.pop("tour_stops")
    assert after == plan


def test_a_stop_removed_after_settling_is_not_replaced(tmp_path):
    _, after = _settle(tmp_path, _plan(9))
    after["tour_stops"] = [s for s in after["tour_stops"] if s["name"] != "Panel2"]
    assert len(_emitted_anchors(after)) == _total_steps(after) == 4
    assert "panel2" not in _emitted_anchors(after)


def test_an_unsupported_library_leaves_the_plan_untouched(tmp_path):
    plan = _plan(4, substrate="reactour")
    done, after = _settle(tmp_path, plan)
    assert done.returncode == 2 and "reactour" in done.stderr
    assert after == plan


def test_an_empty_shortlist_is_an_error(tmp_path):
    assert _settle(tmp_path, _plan(0))[0].returncode == 1
