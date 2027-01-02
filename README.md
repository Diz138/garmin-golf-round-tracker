# Golf Round Tracker (Garmin Connect IQ)

A free lightweight Garmin Connect IQ **Device App** for tracking golf rounds on watches that do not natively support Garmin’s Golf activity.

## Features

- Start / End a round
- Hole-by-hole stroke entry

No course maps. No subscriptions. Just simple, reliable round tracking.

## Screen Flow

```
CourseSelect → HoleSelect → Tracker → End
```

| Screen | Description |
|---|---|
| **CourseSelect** | Pick a course from the list or choose Free Play |
| **HoleSelect** | Choose 9 or 18 holes |
| **Tracker** | Track strokes hole by hole |
| **End** | Round summary — total strokes and score vs par |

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

This runs lint, course data checks, strict type checking for every watch, and tests in the simulator. Run it before opening a PR. GitHub runs the lint and course data checks on every push and PR. The rest need the Garmin SDK, so they only run locally. See [AGENTS.md](AGENTS.md#checks) for details.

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

### Full Checks on GitHub

GitHub can also run the type checks and simulator tests on every PR to `main`. This is off until an admin sets it up once:

1. Create a separate Garmin account for this, with two-factor login off. GitHub can't enter a login code, and the password is handed to a [third-party download tool](https://github.com/lindell/connect-iq-sdk-manager-cli), so don't use your own account.
2. In **Settings → Secrets and variables → Actions → Secrets**, add `GARMIN_USERNAME` and `GARMIN_PASSWORD`.
3. Read [Garmin's SDK agreement](https://developer.garmin.com/downloads/connect-iq/sdks/agreement.html). To accept it, go to the **Variables** tab and set `GARMIN_AGREEMENT_HASH` to `CC737BBBA104D7740D5BBCF27D0F6382`. This also turns the check on. If Garmin changes the agreement, the next download fails until you accept the new one.
4. Open a PR or push to one, and wait for the `full` check to pass.
5. In **Settings → Branches → main**, add `full` to the required checks.

Do step 5 last. GitHub counts a check that is turned off as passed.

### Planned Features
- Total score calculation
- Manual shot tagging
- GPS distance recording
- Local on-device storage of rounds
- Round history browser
- Optional FIT custom-field export
