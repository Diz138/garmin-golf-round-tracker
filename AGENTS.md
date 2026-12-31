# Agent Instructions

## What This App Is

A Garmin Connect IQ Device App written in Monkey C for tracking golf rounds on Garmin watches that do not natively support the Golf activity.

- No course maps, no subscriptions, no runtime networking on the device
- Screen flow: CourseSelect → HoleSelect → Tracker → End → SaveRound

## Target Devices

| Device | Resolution | Display | API Level |
|---|---|---|---|
| Forerunner 255 | 260 × 260 px | MIP, 64 colors | 5.2 |
| Forerunner 255s | 218 × 218 px | MIP, 64 colors | 5.2 |
| Forerunner 265 | 416 × 416 px | AMOLED | 5.2 |
| Forerunner 265s | 360 × 360 px | AMOLED | 5.2 |

All screens are round. The app must work on both display types.

## Architecture

`source/model/RoundModel.mc` is the single source of truth for all app state. Access it via `getApp().model`.

Each screen is a paired View + Delegate:

| Screen | View | Delegate |
|---|---|---|
| Course selection | `CourseSelectView.mc` | `CourseSelectDelegate.mc` |
| Hole selection | `HoleSelectView.mc` | `HoleSelectDelegate.mc` |
| Stroke tracking | `TrackerView.mc` | `TrackerDelegate.mc` |
| Round summary | `EndView.mc` | `EndDelegate.mc` |
| Save or discard | `SaveRoundView.mc` | `SaveRoundDelegate.mc` |
| Reset confirmation | `ConfirmResetView.mc` | `ConfirmResetDelegate.mc` |

- Views render via `Toybox.Graphics`. They do not handle input.
- Delegates extend `WatchUi.BehaviorDelegate`. They do not render.
- Screen transitions: `WatchUi.switchToView()`
- Re-renders: `WatchUi.requestUpdate()`

| Button | Action |
|---|---|
| UP / DOWN | Navigate lists; increment / decrement strokes |
| ENTER | Confirm / advance |
| ESC | Back; from hole 1, asks to reset the round |

## Course Data

All course par data is embedded at compile time via a Python pipeline:

```
tools/courses.py       → fetches API data → writes tools/data/courses.json
tools/course_data.py   → reads JSON → renders Jinja2 template → writes source/data/courseData.mc
```

To add or update courses:
1. Edit `COURSES` in `tools/courses.py`
2. `uv run tools/courses.py` (requires `API_KEY` in `.env`)
3. `uv run tools/course_data.py`
4. Commit both `tools/data/courses.json` and `source/data/courseData.mc`

To change the data structure: edit `tools/templates/courseData.mc.j2`, then re-run `tools/course_data.py`.

Setup:
```bash
cp .env.example .env
uv sync
```

## Key Files

| Path | Purpose |
|---|---|
| `source/App.mc` | App entry point; creates `RoundModel` |
| `source/model/RoundModel.mc` | All app state and scoring logic |
| `source/data/courseData.mc` | Auto-generated — do not edit directly |
| `monkey.jungle` | Monkey C build manifest |
| `tests.jungle` | Adds `tests/` to test builds only |
| `manifest.xml` | App metadata: ID, API level, supported devices |
| `tools/check.py` | Runs every check |
| `tools/lint.py` | Project lint rules |
| `tools/courses.py` | Fetches course data from API |
| `tools/course_data.py` | Generates `courseData.mc` from JSON |
| `tools/templates/courseData.mc.j2` | Jinja2 template for code generation |
| `tools/data/courses.json` | Cached course data (committed to repo) |

## Checks

```bash
uv run tools/check.py            # everything; needs the Garmin SDK, takes about 30 seconds
uv run tools/check.py --static   # only what needs no SDK; runs on every PR
```

Run the full command before you call work done. It opens the Connect IQ simulator and closes it again if it wasn't already running. If the SDK isn't found, set `CIQ_SDK` to its folder.

| Rule | Enforced by |
|---|---|
| Handle values that can be null; annotate types | Strict compiler (`project.typecheck = 3` in `monkey.jungle`), all watches |
| No fixed pixel positions or sizes in `dc` calls and layouts | Lint `no-fixed-pixels` |
| No networking on the watch | Lint `no-networking` |
| Never hand-edit `source/data/courseData.mc` | Course data check regenerates and compares it |
| Courses are in Massachusetts, have 18 holes, and have distinct short names | Course data check |
| Totals and score to par are right, including after a correction | `tests/RoundModelTest.mc` |
| Recording starts with the round, stops at the end, and is discarded on reset | `tests/RoundModelTest.mc` |
| Every screen draws on the largest and smallest watch | `tests/ViewSmokeTest.mc` |
| One lap per hole, even after a correction | **Known bug:** `knownBugCorrectingAHoleRecordsOneLap` |
| Text is readable, on the round screen and on 64-color displays | Human review with a simulator screenshot |
| No Connect IQ APIs above level 5.2 | Human review |

- **Known bugs:** a test named `knownBug...` is expected to fail. When it passes, the check fails until you drop the prefix.
- **Lint limits:** `no-fixed-pixels` reads literal numbers in the call. It can't see a pixel value stored in a variable first.
- **Exceptions:** `lint-ignore <rule> until YYYY-MM-DD: <reason>` on the line or the line above. A reviewer must approve it, and it fails after that date.

## When an Agent Gets Something Wrong

Use `pstack:correct`. Fix the mistake, then stop it from coming back at the highest level that works:

1. Change the design so the mistake can't be made.
2. Make the compiler reject it.
3. Add a lint rule to `tools/lint.py` whose message says what to do instead.
4. Add a test to `tests/`.
5. Write it here, only if it needs judgment.

Prove the new check fails on the real mistake (`tools/test_checks.py` for lint and data rules), then update the table above. One-off mistakes don't need a rule. Mistakes that happen twice do.

## Code Style

- New classes: PascalCase. Existing `golf_round_*` classes keep their names. Everything else: camelCase.
- Indent with 4 spaces.
- Cache repeated accesses to class or global variables in locals. The compiler needs this to narrow nullable fields too.
- Use `has()` before calling APIs that may not exist on every supported watch.
