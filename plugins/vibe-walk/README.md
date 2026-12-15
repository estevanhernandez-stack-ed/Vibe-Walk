# Vibe Walk

**Reads your app's user-facing surfaces, decides whether a spotlight tour is worth building, and when it is, generates a short, instrumented, replayable Driver.js tour with a human-gated anchor pass.**

Most onboarding tools assume a tour is always the answer. Vibe Walk earns the tour first. Discovery reads your codebase. The only thing it asks for is the path to your app, when it does not have one. It ends in a verdict: `build`, `don't-build`, or `cheaper-first`. A "don't build" result carries the same weight as "build."

When the verdict is `build`, a short interview confirms the mode, trigger model, substrate, aha moment and user role. The verdict is advisory: you can build against a different one after one confirmation. The plugin then emits a drop-in tour module that you own, in the same model as shadcn. A tour has 5 steps at most unless you explicitly approve more. The plugin trims extra stops with a warning and always keeps the aha moment. Web apps only in v1.

The module is always Driver.js. When React Joyride, Reactour or NextStep.js fits your app better, the interview says so. You can then build with Driver.js and a workaround, or stop with the plan saved.

## Commands

| Command | What it does |
| --- | --- |
| `/vibe-walk` | Bare router. Reads project state, recommends the next step, asks before launching |
| `/vibe-walk:bootstrap` | First-run setup. Classifies the app, infers framework and substrate, writes `.vibe-walk/config.json` |
| `/vibe-walk:discover` | Phase 1 discovery: surface inventory, aha moment, ranked stops, anchor readiness, and the build verdict |
| `/vibe-walk:walk` | Five interview gates, then the build: anchors, tour module, analytics, trigger wiring |
| `/vibe-walk:vitals` | Read-only structural check of the install, plus anchor drift in an emitted tour |
| `/vibe-walk:evolve-walk` | Reads your local logs and proposes changes to the plugin. Never auto-applies |

## What is in this folder

- `.claude-plugin/`: the plugin manifest.
- `skills/`: one skill per command, plus internal skills (`guide`, `session-logger`, `friction-logger`).
- `CHANGELOG.md`: release history.
- `scripts/`: helpers the skills call, in these groups.
  - `discovery/`: `inventory_surfaces.py` reads docs, routes and components. `anchor_readiness.py` scans for stable selectors. `build_verdict.py` computes the build verdict.
  - `build/`: `substrate_tree.py` picks the tour substrate. `settle_stops.py` writes the final list of stops to the build plan. `emit_tour_module.py` generates the Driver.js module. `emit_analytics.py` generates the analytics adapter and `TOUR_ANALYTICS.md`. `emit_trigger_wiring.py` generates `WIRING.md`.
  - `anchors/`: `inject_anchors.js`, a jscodeshift transform. It adds `data-tour` attributes only where four safety gates pass and routes the rest to `REVIEW_NEEDED.md`. `run_anchors.js` runs it over the stops in the build plan. Their tests are in `__tests__/`.
  - `diagnostics/`: `anchor_drift.py` finds drift between the tour and your source. `a11y_assertions.py` checks the keyboard and screen-reader contract. Both are read-only.

## What it stores, and where

Nothing leaves your machine. The scripts make no network calls, and the logs are local files.

- `.vibe-walk/` in your project: `config.json`, `discovery.json`, `build-plan.json`.
- New files in your app, by default in `src/components/tour/`: `spotlightSteps.ts`, `spotlightTour.ts`, `spotlight.i18n.json`, `tourAnalytics.ts`, `TOUR_ANALYTICS.md` and `WIRING.md`. `REVIEW_NEEDED.md` goes in the app root when anchors need review.
- Edits to your source: `/vibe-walk:walk` adds `data-tour` attributes to the components on the tour. It can also add a `hasSeenSpotlight` flag to your preferences file. You place the rest by hand from `WIRING.md`.
- `~/.claude/plugins/data/vibe-walk/`: append-only session logs and `friction.jsonl`. You can delete the folder at any time. The plugin still works without it.
- `docs/proposed-changes.md`: where `/vibe-walk:evolve-walk` writes its proposals, in a checkout of the Vibe Walk repository.

The generated analytics adapter is a no-op stub until you wire it to your own provider.

## Install

```text
/plugin marketplace add estevanhernandez-stack-ed/vibe-plugins
/plugin install vibe-walk@vibe-plugins
```

Then open your app's repo and run `/vibe-walk`. It sets up first, then points you to discovery.

The helpers need Python 3. The anchor step also needs Node and [jscodeshift](https://github.com/facebook/jscodeshift), which the plugin does not ship. If your project does not have it, the plugin asks before it adds it: `npm install --save-dev jscodeshift`.

## More

- [Repository README](https://github.com/estevanhernandez-stack-ed/Vibe-Walk#readme)
- [CHANGELOG](https://github.com/estevanhernandez-stack-ed/Vibe-Walk/blob/main/plugins/vibe-walk/CHANGELOG.md)
- [Vibe Plugins marketplace](https://github.com/estevanhernandez-stack-ed/vibe-plugins): the rest of the family

Built by [626Labs LLC](https://626labs.dev), Fort Worth, TX. MIT license.
