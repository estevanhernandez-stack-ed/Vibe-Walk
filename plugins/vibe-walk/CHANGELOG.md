# Changelog

All notable changes to the vibe-walk plugin are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.3.1] — 2026-12-15 · the build works from an installed copy

**If you wired analytics into a tour from v0.3.0 or earlier, check that tour now.** The old guide used callbacks that switch off Next, the close button and ESC, so users cannot leave the tour. Generate it again, or remove `onNextClick` and `onDestroyStarted` from the `driver()` call.

Re-run `/vibe-walk:walk` for any tour built from 6 or more candidate stops. Its analytics can report finished tours as skipped, and it can be missing the aha moment.

### Fixed

- **Analytics no longer traps users in the tour.** `TOUR_ANALYTICS.md` wired `onNextClick` and `onDestroyStarted`, and Driver.js stops acting by itself once those are set. The adapter now only listens, through `onHighlightStarted` and `onDestroyed`. The guide shows your whole tour file with the added lines marked, so the progress count and focus return stay in place.
- **Analytics events carry step numbers.** The adapter read `step.index`, which Driver.js does not have, so every close counted as skipped. It also failed the type check.
- **Step text is written for your users.** It came from the first block comment in the component's file, which could be a lint directive. `/vibe-walk:walk` now writes a title and a description for each step and shows them to you. A step without them is named in a warning.
- **A `?tour` link works on a first visit.** The link and the auto-start each opened a tour, so the "seen" flag was never saved and focus was lost on close.
- **`WIRING.md` contains the code.** It pointed at snippets that were never saved to a file.
- **The anchor step runs from an installed plugin.** The skill called `node_modules/.bin/jscodeshift` and a script path that exist only in a checkout of this repo. The new `run_anchors.js` uses your app's own `jscodeshift`. If it is missing, the plugin asks before it adds it.
- **The halt for review happens.** The old command lost the list of components it could not anchor, so `REVIEW_NEEDED.md` was never written and the build went on with steps that pointed at nothing. Every stop is now anchored, already anchored, or listed for review.
- **A build resumes after a review.** A component you anchored by hand counted as unresolved on the next run.
- **The anchor goes on the component you named.** In a file with several components it went on the first one. A file where the choice is unclear goes to review, and so does a root that renders no element, such as `ThemeProvider`.
- **Only the attribute is added to your source.** The codemod reprinted the whole element, which rewrote 762 lines of one real component.
- **The aha moment stays in the tour.** With 7 or more candidates it was moved near the end of the list, then trimmed off. Discovery lists 8 to 12.
- **The step count matches the tour.** The analytics adapter counted the candidates, not the steps, so finishing a trimmed tour was reported as skipped.
- **A stop without an anchor name gets the same one everywhere.** The codemod and the tour module derived it differently.
- **`/vibe-walk:bootstrap` saves `app_path`**, which `/vibe-walk:discover` reads. An older config is completed on the next run.

### Changed

- **A tour library is never recorded and then ignored.** Only Driver.js has an emitter. When React Joyride, Reactour or NextStep.js fits better, the interview says so and offers two choices: Driver.js with a workaround, or stop with the plan saved. The emitter refuses any other value. Before, you got Driver.js whatever you chose.
- **A tour can pass 5 steps on your explicit yes.** The cap always promised this and had no way to do it. The approved count is stored as `step_cap_approved`.

### Added

- `scripts/build/settle_stops.py`, which writes the tour's final stops to the build plan before any source file changes.
- A README inside the plugin folder, and a listing icon.

## [0.3.0] — 2026-06-09 · keyboard/AT contract — focus return + emit-time a11y assertions

GAP-11 of the quality-net gap analysis (vibe-plugins `docs/quality-net-gap-analysis-2026-06-09.md`). The emitted tour runs in front of brand-new users — the highest-stakes accessibility surface a host app has — and nothing verified it.

### Added

- **Focus return in the emitted runner.** `spotlightTour.ts` now captures `document.activeElement` before `drive()` and restores it in `onDestroyed` — closing the tour hands keyboard focus back instead of stranding it on `document.body`.
- **`diagnostics/a11y_assertions.py`** — mechanical keyboard/AT contract checks over any emitted tour: keyboard control enabled, escape hatch intact (ESC + close button), nav buttons present, focus return wired, destroy hook present, per-step popover copy. fail/warn severities. A script, not a checklist — prose-only enforcement rots (the family's GAP-02 lesson).
- **`/walk` emit-time gate** — fail-level findings block hand-off; warn-level findings surface verbatim in the hand-off message.
- **`/vitals` Check #9** — host-side a11y assertions beside the anchor-drift check (#8). Report sums now run to 9.
- 14 new tests including emitter self-coherence (the emitter's own output must pass its own gate). Suite at 219.

### Migration note (GAP-22 discipline)

Tours emitted by **v0.2.0 and earlier lack the focus-return pair** — `/vitals` Check #9 reports them as `focus-return-missing` (warn). Re-emit with v0.3.0, or hand-add the `document.activeElement` capture + `.focus()` restore around `driver()`. Verified against the real Celestia3 walk-emitted tour: passes every fail-level assertion, warns exactly on focus return, as expected for a v0.2.0 emission.

### Fixed

- Personal-path docstring example scrubbed from `emit_tour_module.py` (promotion-checklist burn-down row cleared).

## [0.2.0] — 2026-06-09 · i18n-ready step copy

### Added

- **`spotlight.i18n.json`** — step copy externalized to a sibling translation file keyed `spotlight.step.<anchor>.{title,description}`; the emitted `spotlightSteps.ts` reads keys through a `t()` helper with inline English fallbacks.

### Migration note (backfilled — owed since release)

Tours emitted by **v0.1.0 carry inline-only copy** with no i18n file and no `t()` helper. They keep working untouched (fallbacks are the same strings), but to localize a v0.1.0 tour you must re-emit with v0.2.0+ — there is no in-place upgrade path. This note was demanded by the v0.2.0 followups ledger and never shipped; backfilled 2026-06-09 under the promotion-checklist contract-change rule (GAP-22).

## [0.1.0] — 2026-06-08 · first release

Initial marketplace release: discovery with the build/don't-build verdict, Driver.js spotlight tour emission with the human-gated anchor pass, 6-event analytics adapter, trigger wiring, session + friction logging.
