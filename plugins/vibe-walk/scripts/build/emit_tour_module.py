"""
emit_tour_module.py — Phase 2 tour generator: Driver.js drop-in module emitter.

Pure function. No I/O. No side effects.

emit_module(build_plan: dict) -> dict
  Returns {"files": {"<relpath>": "<contents>", ...}, "warnings": [...]}

Emits three files for the Driver.js / Shape A (drop-in module) path:

  spotlightSteps.ts
    A DriveStep[] array. Each entry uses a data-tour="<anchor>" selector (D4).
    The aha moment is step 1 on a tour of 3 stops or fewer, and second to last
    on a longer one. Copy is benefit-led,
    ≤25 words per description, register matched to the build-plan audience.
    Step copy is referenced via a tiny t() helper that reads from
    spotlight.i18n.json with inline English fallbacks — see i18n below.

  spotlightTour.ts
    The driver({...}) runner. Wires:
      - popoverClass (derived from app name)
      - showProgress: true (progress indicator, +12% completion, cheap to ship)
      - showButtons: ['next', 'previous', 'close']
      - onDestroyed → focus return (a11y) + onDone callback
      - startSpotlightTour(onDone?) export (primary call surface)
      - replaySpotlightTour export (persistent, ungated replay entry point)
      - SSR guard (typeof window check — driver.js is browser-only)

  spotlight.i18n.json
    Sibling translation file keyed by step name + field. Schema:
      "spotlight.step.<anchor>.title":       "<title text>"
      "spotlight.step.<anchor>.description": "<description text>"
    The emitted spotlightSteps.ts imports this file and references each key
    via a t(key, fallback) helper. To localize, hosts either replace the
    JSON contents or merge keys into their existing i18n bundle. Removing
    the file does not break the tour — the inline fallbacks remain.

Decision constraints honored:
  D1 — Cap at 5 steps. If build-plan has >5 stops, emit the top 5 by rank,
        always keeping the aha moment, and add a warnings entry recommending a
        split tour. A longer tour needs `step_cap_approved` in the build-plan.
  D2 — Drop-in module (Shape A) only. Config-only (Shape B) is not emitted here.
  D3 — Driver.js is the only substrate this version can emit. Any other value
        raises UnsupportedSubstrateError instead of emitting Driver.js anyway.
  D4 — data-tour="<kebab-semantic-name>" selectors; no class selectors.

Reference target: Celestia3 spotlightSteps.ts + spotlightTour.ts
(feat/spotlight-tour branch — the calibre to match).

Source: docs/inputs/research/_seed.md §2 (D1–D4), §3 Phase 2, §4 GENERATE list.
"""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_STEP_CAP = 5
_DESCRIPTION_CAP = 25  # words

# What this version has an emitter for. substrate_tree.py can recommend more.
SUPPORTED_SUBSTRATES = ("driver.js",)

# Audience registers: copy style hints
_AUDIENCE_REGISTERS = {
    "b2c": "warm",
    "b2b": "authoritative-roi",
    "technical": "sparse",
    "domain_expert": "sparse",
    "power_user": "sparse",
}

# Driver.js popover sides/aligns for layout variety
_SIDE_CYCLE = ["right", "bottom", "bottom", "top", "left"]
_ALIGN_CYCLE = ["start", "start", "center", "center", "end"]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class UnsupportedSubstrateError(ValueError):
    """The build-plan names a tour library this version has no emitter for."""


def resolve_stops(build_plan: dict) -> dict:
    """
    Settle which stops the tour has, in tour order.

    The anchor pass, the tour module and the analytics adapter all have to agree
    on this list. When each read ranked_shortlist for itself they did not:
    anchors went into components the tour never visits, and TOTAL_STEPS counted
    stops that had been trimmed, so tour_completed could not fire.

    Reads `tour_stops` when the build-plan already carries it (settle_stops.py
    writes it, and a builder may have removed a stop from it), else
    ranked_shortlist sorted by rank.

    Returns {"stops": [...], "warnings": [...]}. Every stop has an `anchor`.
    Raises UnsupportedSubstrateError for a substrate with no emitter.
    """
    substrate = build_plan.get("substrate") or "driver.js"
    if substrate not in SUPPORTED_SUBSTRATES:
        raise UnsupportedSubstrateError(
            f"This version of vibe-walk can only generate a Driver.js tour. "
            f"The build-plan asks for {substrate}. Set substrate to driver.js, "
            f"or build the {substrate} tour by hand from the build-plan."
        )

    warnings: list[str] = []
    settled = build_plan.get("tour_stops")
    stops = list(settled) if settled else _sorted_stops(build_plan)
    stops = [{**s, "anchor": _anchor_for(s, i)} for i, s in enumerate(stops)]
    aha_surface: str = (build_plan.get("aha_moment") or {}).get("surface", "")

    # D1 — trim by rank first, then order. Ordering first moved the aha moment
    # to second-to-last of the full shortlist, where the cut removed it.
    cap = _step_cap(build_plan)
    if len(stops) > cap:
        kept = stops[:cap]
        aha = next((s for s in stops if _is_surface(s, aha_surface)), None)
        if aha is not None and aha not in kept:
            kept[-1] = aha
        warnings.append(
            f"D1 step cap: build-plan has {len(stops)} stops — emitting the top "
            f"{cap} only. {len(stops) - cap} stop(s) trimmed. "
            f"Recommend splitting into a first-run tour (aha moment + core surfaces) "
            f"+ a separate feature-discovery tour for advanced surfaces."
        )
        stops = kept
    elif len(stops) > _STEP_CAP:
        warnings.append(
            f"D1 step cap: this tour has {len(stops)} steps, past the default cap of "
            f"{_STEP_CAP}, on your approval. Completion drops on longer tours. "
            f"Consider a split: a first-run tour + a feature-discovery tour."
        )

    return {"stops": _order_stops_contextually(stops, aha_surface), "warnings": warnings}


def emit_module(build_plan: dict) -> dict:
    """
    Emit a Driver.js drop-in tour module from a resolved build-plan.

    Parameters
    ----------
    build_plan : dict
        The fully resolved .vibe-walk/build-plan.json (as a Python dict).
        Required keys: substrate, ranked_shortlist, aha_moment, audience,
        app_path, anchor_attr.

    Returns
    -------
    dict:
        "files"    — dict of {relative_path: file_contents}
        "warnings" — list of warning strings (empty when clean)
    """
    resolved = resolve_stops(build_plan)
    stops: list[dict] = resolved["stops"]
    warnings: list[str] = resolved["warnings"]

    # Derive app-slug for naming (popoverClass, file name prefix)
    app_slug = _derive_app_slug(build_plan.get("app_path", "my-app"))
    audience = build_plan.get("audience", "b2c")

    # Build the i18n dict first so the steps file can reference its keys
    # while keeping inline English fallbacks intact.
    step_copy = _build_step_copy(stops, audience)
    warnings.extend(_step_copy_warnings(stops))
    i18n_content = _emit_i18n_json(step_copy)

    # Emit the three files
    steps_content = _emit_steps_file(stops, step_copy, app_slug)
    runner_content = _emit_runner_file(app_slug, stops)

    return {
        "files": {
            "spotlightSteps.ts": steps_content,
            "spotlightTour.ts": runner_content,
            "spotlight.i18n.json": i18n_content,
        },
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Steps file emitter
# ---------------------------------------------------------------------------

def _emit_steps_file(stops: list[dict], step_copy: list[dict], app_slug: str) -> str:
    """
    Emit the spotlightSteps.ts file: a DriveStep[] array.

    Each stop entry has:
      element: '[data-tour="<anchor>"]'
      popover: { title, description, side, align }

    Title + description go through a tiny t() helper that reads from
    spotlight.i18n.json (sibling file) with inline English fallbacks.
    Removing or breaking the JSON does NOT blank the tour — fallbacks remain.

    Copy is benefit-led, ≤25 words per description, register matched to audience.
    """
    lines: list[str] = [
        "// spotlightSteps.ts",
        "// Generated by vibe-walk emit_tour_module — edit freely.",
        "// Step copy is referenced via t() with fallbacks; live strings in",
        "// spotlight.i18n.json. Replace the JSON to localize.",
        "import type { DriveStep } from 'driver.js';",
        "import spotlightI18n from './spotlight.i18n.json';",
        "",
        "// Local i18n helper — reads from spotlight.i18n.json, falls back to inline English.",
        "// To localize: replace spotlight.i18n.json contents, or merge keys into your i18n bundle.",
        "type I18nDict = Record<string, string>;",
        "const _i18n: I18nDict = spotlightI18n as I18nDict;",
        "function t(key: string, fallback: string): string {",
        "  return _i18n[key] ?? fallback;",
        "}",
        "",
        f"export const SPOTLIGHT_STEPS: DriveStep[] = [",
    ]

    for i, stop in enumerate(stops):
        anchor = stop.get("anchor") or stop.get("name", f"stop-{i}")
        side = _SIDE_CYCLE[i % len(_SIDE_CYCLE)]
        align = _ALIGN_CYCLE[i % len(_ALIGN_CYCLE)]

        title_key = _i18n_key(anchor, "title")
        description_key = _i18n_key(anchor, "description")
        title_fallback = _ts_string(step_copy[i]["title"])
        description_fallback = _ts_string(step_copy[i]["description"])

        lines.append("  {")
        lines.append(f"    element: '[data-tour=\"{anchor}\"]',")
        lines.append("    popover: {")
        lines.append(f"      title: t('{title_key}', '{title_fallback}'),")
        lines.append(f"      description: t('{description_key}', '{description_fallback}'),")
        lines.append(f"      side: '{side}',")
        lines.append(f"      align: '{align}',")
        lines.append("    },")
        lines.append("  },")

    lines.append("];")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# i18n helpers — step copy extraction + JSON emitter
# ---------------------------------------------------------------------------

def _i18n_key(anchor: str, field: str) -> str:
    """
    Build the i18n key for a step field.
    Schema: spotlight.step.<anchor>.<field> where field ∈ {title, description}.
    """
    return f"spotlight.step.{anchor}.{field}"


def _build_step_copy(stops: list[dict], audience: str) -> list[dict]:
    """
    Build per-step copy (title + description) using the audience register.

    A stop's own `title` and `description` win: /vibe-walk:walk writes them to
    tour_stops for the end user. Without them the text is a placeholder made
    from the component name, and emit_module warns about it.

    Returns a list parallel to stops; each entry carries:
      "_anchor"     — anchor name (for i18n key construction)
      "title"       — generated title
      "description" — generated description

    Centralizes copy generation so the steps emitter and the i18n emitter
    pull from the same source of truth (no drift between them).
    """
    register = _AUDIENCE_REGISTERS.get(audience, "warm")
    copy: list[dict] = []
    for i, stop in enumerate(stops):
        anchor = stop.get("anchor") or stop.get("name", f"stop-{i}")
        name = stop.get("name", anchor)
        purpose = stop.get("purpose", "")
        copy.append({
            "_anchor": anchor,
            "title": _written(stop, "title") or _generate_title(name, purpose, register, i),
            "description": _truncate_words(_written(stop, "description"), _DESCRIPTION_CAP)
            or _generate_description(name, purpose, register, i),
        })
    return copy


def _written(stop: dict, field: str) -> str:
    """The stop's own step text on one line, or "" when nobody wrote any."""
    return " ".join(str(stop.get(field) or "").split())


def _step_copy_warnings(stops: list[dict]) -> list[str]:
    """Name the stops whose text is a placeholder or gets cut."""
    warnings: list[str] = []
    missing = [s.get("name") or s["anchor"] for s in stops
               if not (_written(s, "title") and _written(s, "description"))]
    if missing:
        warnings.append(
            f"Step text: placeholder text, made from the component name, for: "
            f"{', '.join(missing)}. Write a title and a description in tour_stops, "
            f"then emit again."
        )
    for s in stops:
        count = len(_written(s, "description").split())
        if count > _DESCRIPTION_CAP:
            warnings.append(
                f"Step text: the description for {s.get('name') or s['anchor']} has "
                f"{count} words and was cut to {_DESCRIPTION_CAP}."
            )
    return warnings


def _ts_string(text: str) -> str:
    """Escape text for a single-quoted TypeScript string."""
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _emit_i18n_json(step_copy: list[dict]) -> str:
    """
    Emit spotlight.i18n.json — a flat key/value map of i18n keys to English copy.

    Schema:
      {
        "spotlight.step.<anchor>.title":       "<title>",
        "spotlight.step.<anchor>.description": "<description>"
      }

    Hosts localize by replacing this file's contents (or merging keys into
    their i18n bundle). Order matches the steps emission order — readability
    only; runtime lookup is by key, order doesn't matter.
    """
    i18n_dict: dict = {}
    for entry in step_copy:
        anchor = entry["_anchor"]
        i18n_dict[_i18n_key(anchor, "title")] = entry["title"]
        i18n_dict[_i18n_key(anchor, "description")] = entry["description"]
    return json.dumps(i18n_dict, indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------------------
# Runner file emitter
# ---------------------------------------------------------------------------

def _emit_runner_file(app_slug: str, stops: list[dict], analytics: bool = False) -> str:
    """
    Emit the spotlightTour.ts runner file. With analytics=True, the same file with
    the tourAnalytics.ts calls in place, which TOUR_ANALYTICS.md shows the builder.

    Matches the Celestia3 calibre:
      - import driver from driver.js
      - driver({showProgress, showButtons, popoverClass, steps, onDestroyed}) .drive()
      - a11y focus return — capture document.activeElement before drive(),
        restore it in onDestroyed so closing the tour hands focus back
      - startSpotlightTour(onDone?) export — the primary call surface
      - replaySpotlightTour export — persistent, ungated replay entry point
      - SSR guard (typeof window check) — driver.js is browser-only
    """
    popover_class = f"{app_slug}-spotlight"

    # Only onHighlightStarted and onDestroyed: they report, and Driver.js keeps
    # control. See emit_analytics.py for the callbacks that take it away.
    a_import = a_started = a_hook = a_closed = ""
    replay = "export const replaySpotlightTour = (): void => startSpotlightTour();"
    if analytics:
        a_import = (
            "import { emitTourClosed, emitTourReplayed, emitTourStarted, onHighlightStarted } "
            "from './tourAnalytics'; // analytics\n"
        )
        a_hook = "    onHighlightStarted, // analytics\n"
        a_closed = "      emitTourClosed(); // analytics\n"
        a_started = "  emitTourStarted({ tour_id: 'spotlight' }); // analytics\n"
        replay = (
            "export const replaySpotlightTour = (): void => {\n"
            "  emitTourReplayed({ tour_id: 'spotlight' }); // analytics\n"
            "  startSpotlightTour();\n"
            "};"
        )

    content = f"""\
// spotlightTour.ts
// Generated by vibe-walk emit_tour_module — edit freely.
// SSR guard: driver.js is browser-only; this module is client-side only.
// Do NOT import server-side (Next.js: use dynamic import with ssr: false,
// or call only inside useEffect / onClick handlers).
import {{ driver }} from 'driver.js';
import 'driver.js/dist/driver.css';
import {{ SPOTLIGHT_STEPS }} from './spotlightSteps';
{a_import}
let tour: ReturnType<typeof driver> | undefined;

/**
 * Starts the spotlight tour. `onDone` runs once when the tour is destroyed —
 * covers finishing the last step, the close button, and ESC.
 *
 * Replay entry point: call this function at any time (from a help menu,
 * a "Take the Tour" button, etc.) — it is persistent and ungated.
 *
 * SSR: always call this inside a browser context (useEffect, onClick, etc.).
 * typeof window guard is enforced below.
 */
export function startSpotlightTour(onDone?: () => void): void {{
  // SSR guard — driver.js requires a browser DOM; bail out on SSR/SSG renders.
  if (typeof window === 'undefined') return;

  // One tour at a time: a first visit through a ?tour link asks for two starts.
  if (tour?.isActive()) return;

  // a11y — remember where keyboard focus was so it can be handed back when
  // the tour closes. Without this, focus strands on document.body and
  // keyboard / screen-reader users restart navigation from the top.
  const previouslyFocused =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  tour = driver({{
    showProgress: true,
    showButtons: ['next', 'previous', 'close'],
    popoverClass: '{popover_class}',
    steps: SPOTLIGHT_STEPS,
{a_hook}    onDestroyed: () => {{
{a_closed}      previouslyFocused?.focus();
      onDone?.();
    }},
  }});
{a_started}  tour.drive();
}}

/**
 * Replay export — persistent, ungated. Wire to any "Take the Tour" / help
 * surface. No first-run gate; fires any time the user wants a replay.
 * Alias of startSpotlightTour with no onDone callback.
 */
{replay}
"""
    return content


# ---------------------------------------------------------------------------
# Copy generation helpers
# ---------------------------------------------------------------------------

def _generate_title(name: str, purpose: str, register: str, index: int) -> str:
    """
    Generate a short, benefit-led title for a tour step.
    Derived from the surface name + purpose.
    Titles are proper nouns, ≤8 words.
    """
    # Clean up the name (kebab-case → words)
    words = name.replace("-", " ").replace("_", " ")
    words = _split_pascal(re.sub(r"\s+", " ", words).strip())

    # Capitalise first word
    if words:
        words = words[0].upper() + words[1:]

    # Register-specific framing
    if register == "authoritative-roi":
        if purpose:
            # B2B: lead with the capability
            title = _truncate_words(purpose, 6) or words
        else:
            title = words
    elif register == "sparse":
        # Technical: name only, no editorialising
        title = words
    else:
        # B2C warm: add a touch of personality
        title = words

    return _truncate_words(title, 8)


def _generate_description(name: str, purpose: str, register: str, index: int) -> str:
    """
    Generate a benefit-led description ≤25 words.
    Derived from the surface purpose; padded with register-appropriate framing.
    Hard-enforced: truncated to 25 words before return.
    """
    if purpose and len(purpose.strip()) > 0:
        base = purpose.strip()
    else:
        # Fallback: derive from name
        words = _split_pascal(name.replace("-", " ").replace("_", " ").strip())
        base = words[0].upper() + words[1:] if words else name

    # Register-specific suffix framing
    if register == "authoritative-roi":
        # B2B: ROI-oriented, authoritative
        desc = _make_benefit_led(base, "Saves setup time and keeps your team aligned.")
    elif register == "sparse":
        # Technical: just the fact, no editorialising
        desc = base
    else:
        # B2C warm: friendly, action-oriented
        desc = _make_benefit_led(base, "Your starting point.")

    # HARD CAP: ≤25 words (D1-honest / GENERATE constraint)
    return _truncate_words(desc, _DESCRIPTION_CAP)


def _split_pascal(text: str) -> str:
    """'NatalCompass' → 'Natal Compass', 'AIOracle' → 'AI Oracle'."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", text)


def _make_benefit_led(base: str, fallback_suffix: str) -> str:
    """
    Ensure description is benefit-led. If it already starts with a verb or
    benefit framing, leave it. Otherwise, use it as-is (it came from purpose
    which should already be descriptive).
    """
    # Strip trailing period
    text = base.rstrip(".")
    # If it's very short (≤4 words), append the register-appropriate hint
    if len(text.split()) <= 4:
        return f"{text} — {fallback_suffix}"
    return text


def _truncate_words(text: str, max_words: int) -> str:
    """Truncate text to at most max_words words, stripping trailing punctuation."""
    words = text.split()
    if len(words) <= max_words:
        return text
    truncated = " ".join(words[:max_words])
    # Clean trailing partial punctuation
    truncated = truncated.rstrip(",;:")
    return truncated


# ---------------------------------------------------------------------------
# Build-plan helpers
# ---------------------------------------------------------------------------

def _step_cap(build_plan: dict) -> int:
    """
    5, unless the builder approved a longer tour. `step_cap_approved` is the
    number they said yes to. Only a whole number above 5 counts as an approval.
    """
    approved = build_plan.get("step_cap_approved")
    if isinstance(approved, int) and not isinstance(approved, bool) and approved > _STEP_CAP:
        return approved
    return _STEP_CAP


def _anchor_for(stop: dict, index: int) -> str:
    """The stop's data-tour value (D4): its own anchor, else its kebab-cased name."""
    if stop.get("anchor"):
        return stop["anchor"]
    words = re.sub(r"([a-z0-9])([A-Z])|([A-Z])([A-Z][a-z])", r"\1\3-\2\4", stop.get("name") or "")
    return re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-") or f"stop-{index}"


def _is_surface(stop: dict, surface: str) -> bool:
    return bool(surface) and surface in (stop.get("name"), stop.get("anchor"))


def _sorted_stops(build_plan: dict) -> list[dict]:
    """
    Return the ranked_shortlist sorted by 'rank' (ascending = highest priority).
    Stops without a rank key sort to the end.
    """
    shortlist = build_plan.get("ranked_shortlist", [])
    return sorted(shortlist, key=lambda s: s.get("rank", 9999))


def _order_stops_contextually(stops: list[dict], aha_surface: str) -> list[dict]:
    """
    Context-dependent stop ordering (cowpath-earned rule):

    <= 3 stops: aha-first
        The aha-moment stop is moved to position 0. Short tours benefit from
        immediate emotional payoff — there isn't enough context to build to it.

    4+ stops: orientation-first → aha near the END (earned-payoff arc)
        The aha-moment stop is moved to the second-to-last position. The tour
        starts with orientation stops (sidebar, shell, feed) and builds toward
        the emotional payoff. This matches the Celestia3 cowpath design:
        sidebar nav first → natal chart last.

    If aha_surface is not found in stops, return stops unchanged.
    """
    if not aha_surface:
        return stops

    aha_idx = None
    for i, stop in enumerate(stops):
        if stop.get("name") == aha_surface or stop.get("anchor") == aha_surface:
            aha_idx = i
            break

    if aha_idx is None:
        return stops  # aha stop not in list — no reorder

    n = len(stops)

    if n <= 3:
        # Aha-first: move aha to position 0
        if aha_idx == 0:
            return stops  # already first
        reordered = [stops[aha_idx]] + stops[:aha_idx] + stops[aha_idx + 1:]
        return reordered
    else:
        # Orientation-first: move aha to second-to-last position (n-2)
        # "Near the end" but not the very last stop — last stop is typically
        # an escape hatch (AI chat, replay button, etc.).
        # If there's only 1 non-aha stop after the proposed position, place aha last.
        target_pos = max(n - 2, 1)  # at least position 1, at most n-2
        if aha_idx == target_pos:
            return stops  # already in position
        # Remove aha from current position and insert at target
        remaining = stops[:aha_idx] + stops[aha_idx + 1:]
        reordered = remaining[:target_pos] + [stops[aha_idx]] + remaining[target_pos:]
        return reordered


def _reorder_aha_first(stops: list[dict], aha_surface: str) -> list[dict]:
    """
    Legacy wrapper — preserved for any external callers that imported this directly.
    Delegates to _order_stops_contextually.
    """
    return _order_stops_contextually(stops, aha_surface)


def _derive_app_slug(app_path: str) -> str:
    """
    Derive a kebab-case app slug from the app_path for use in class names.
    '/projects/my-cool-app' → 'my-cool-app'
    '/path/to/Celestia3' → 'celestia3'
    """
    name = Path(app_path).name if app_path else "app"
    # Lower-case + kebab
    slug = name.lower()
    # Replace non-alphanumeric (except hyphens) with hyphens
    slug = re.sub(r"[^a-z0-9\-]", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "app"
