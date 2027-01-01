# Golf Round Tracker (Garmin Connect IQ)

A free lightweight Garmin Connect IQ **Device App** for tracking golf rounds on watches that do not natively support Garmin’s Golf activity.

## Features

- Start / End a round
- Hole-by-hole stroke entry

No course maps. No subscriptions. Just simple, reliable round tracking.

## Screen Flow

```
CourseSelect → HoleSelect → Tracker → End → SaveRound
```

| Screen | Description |
|---|---|
| **CourseSelect** | Pick a course from the list or choose Free Play |
| **HoleSelect** | Choose 9 or 18 holes |
| **Tracker** | Track strokes hole by hole |
| **End** | Round summary — total strokes and score vs par |
| **SaveRound** | Save or discard the recorded activity |

## Supported Devices

This is a Connect IQ **Device App** and will run on Garmin watches that:

- Support Connect IQ
- Have GPS
- Meet the minimum API level defined in `manifest.xml`

Initial development target:

- Forerunner 255 & 265 series

Additional devices can be added after testing.

## Development Setup

### Prerequisites

- [Java 11+](https://adoptium.net)
- [Garmin Connect IQ SDK](https://developer.garmin.com/connect-iq/sdk/) (install via SDK Manager)
- [VS Code](https://code.visualstudio.com) with the [Monkey C extension](https://marketplace.visualstudio.com/items?itemName=garmin.monkey-c)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python package manager, for course data scripts)

For full Garmin SDK setup instructions, see the [Connect IQ Getting Started Guide](https://developer.garmin.com/connect-iq/connect-iq-basics/getting-started/).

### Watch App

1. Clone the repo and open it in VS Code
2. The Monkey C extension will detect `monkey.jungle` automatically
3. Press `Cmd+Shift+P` → **Monkey C: Build and Run** to launch in the simulator
4. Select your target device when prompted (Forerunner 255 or 265)

A `developer_key` is required to sign builds. Generate one via `Cmd+Shift+P` → **Monkey C: Generate Developer Key** and place it in the project root. It is gitignored and must be created locally.

### Checks

```bash
uv run tools/check.py
```

This runs lint, course data and docs checks, strict type checking for every watch, and tests in the simulator. Run it before opening a PR. GitHub runs the lint, course data and docs checks on every push and PR. The rest need the Garmin SDK, so they only run locally.

Turn on the pre-push hook once per clone, so every push runs them for you:

```bash
git config core.hooksPath .githooks
```

The hook checks the files in your folder, so commit your changes before you push. See [AGENTS.md](AGENTS.md#checks) for details.

### Course Data Scripts

The scripts in `tools/` fetch course data from the [Golf Course API](https://golfcourseapi.com) and generate Monkey C source code from the results.

1. Copy `.env.example` to `.env` and add your API key:
   ```bash
   cp .env.example .env
   ```

2. Install dependencies with uv:
   ```bash
   uv sync
   ```

3. To add a course, add it to `COURSES` in `tools/courses.py`.

4. Fetch course data (writes `tools/data/courses.json`):
   ```bash
   uv run tools/courses.py
   ```

5. Generate Monkey C source from the fetched data (writes `source/data/courseData.mc`):
   ```bash
   uv run tools/course_data.py
   ```

6. Commit both generated files together.

To change the structure of the generated code, edit `tools/templates/courseData.mc.j2` and repeat step 5.

### Planned Features
- Manual shot tagging
- GPS distance recording
- Local on-device storage of rounds
- Round history browser
- Optional FIT custom-field export
