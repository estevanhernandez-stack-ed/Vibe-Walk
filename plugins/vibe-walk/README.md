# Vibe Walk

**Reads your app's user-facing surfaces, decides whether a spotlight tour is worth building, and when it is, generates a short, instrumented, replayable Driver.js tour with a human-gated anchor pass.**

Most onboarding tools assume a tour is always the answer. Vibe Walk earns the tour first. Discovery runs on your codebase and asks you nothing. It ends in a verdict: `build`, `don't-build`, or `cheaper-first`. A "don't build" result carries the same weight as "build."

When the verdict is `build`, a short interview picks the trigger model, substrate, aha moment and user role. The plugin then emits a drop-in tour module that you own, in the same model as shadcn. Tours are capped at 5 steps by default, and the plugin asks for approval before exceeding that. Web apps only in v1.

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
  - `build/`: `substrate_tree.py` picks the tour substrate. `emit_tour_module.py` writes the Driver.js module. `emit_analytics.py` writes the analytics adapter and `TOUR_ANALYTICS.md`. `emit_trigger_wiring.py` writes `WIRING.md`.
  - `anchors/`: `inject_anchors.js`, a jscodeshift transform. It adds `data-tour` attributes only where four safety gates pass and routes the rest to `REVIEW_NEEDED.md`.
  - `diagnostics/`: `anchor_drift.py` finds drift between the tour and your source. `a11y_assertions.py` checks the keyboard and screen-reader contract. Both are read-only.

## What it stores, and where

The plugin states that nothing leaves your machine.

- `.vibe-walk/` in your project: `config.json`, `discovery.json`, `build-plan.json`.
- Emitted into your app: the tour module, `tourAnalytics.ts`, `TOUR_ANALYTICS.md`, `WIRING.md`, and `REVIEW_NEEDED.md` when anchors need review.
- `~/.claude/plugins/data/vibe-walk/`: append-only session logs and `friction.jsonl`. You can delete the folder at any time. The plugin still works without it.

The generated analytics adapter is a no-op stub until you wire it to your own provider.

## Install

```text
/plugin marketplace add estevanhernandez-stack-ed/vibe-plugins
/plugin install vibe-walk@vibe-plugins
```

Then open your app's repo and run `/vibe-walk:discover`.

## More

- [Repository README](https://github.com/estevanhernandez-stack-ed/Vibe-Walk#readme)
- [CHANGELOG](https://github.com/estevanhernandez-stack-ed/Vibe-Walk/blob/main/plugins/vibe-walk/CHANGELOG.md)
- [Vibe Plugins marketplace](https://github.com/estevanhernandez-stack-ed/vibe-plugins): the rest of the family

Built by [626Labs LLC](https://626labs.dev), Fort Worth, TX. MIT license.
