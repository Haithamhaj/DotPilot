# DotPilot

**Local Mac controls for a connected ChatGPT dot** · v0.2.8 preview
Created by **Haitham Hamadneh**, with development assistance from OpenAI Codex.

Ask your dot to open Clock, select Stopwatch and check that Start is visible. DotPilot gives it a local command for each action and a way to inspect the result. The dot plans the steps. This independent project is unaffiliated with OpenAI or Apple.

## Already installed? Ask your agent to update

> Update my installed DotPilot from https://github.com/Haithamhaj/DotPilot. Read SETUP.md in a fresh checkout. Preserve my local data. If my version predates 0.2.6 use bash update.sh update from the checkout. Verify the installed version and report the backup path.

From 0.2.6 onward use `~/.codex/skills/dotpilot/scripts/mac check-update`, then `mac update` or `mac rollback` with the same full path. See [updates and recovery](SETUP.md#updates-and-recovery).

## Installing with Claude Code or another agent?

[Read the setup and permissions guide](SETUP.md) · [Which app needs Accessibility?](SETUP.md#3-accessibility--which-app-should-i-allow)

Give your agent this prompt:

> Install DotPilot from https://github.com/Haithamhaj/DotPilot on this Mac. Read AGENTS.md and SETUP.md. Include Chrome webview, run offline checks and verify example.org. Preserve existing tools. My ChatGPT dot will control this Mac. Give me its permission check prompt. Report blockers. Ask before installing Chrome or changing system settings.

**One installer includes public web browsing.** With Google Chrome in /Applications, setup downloads the browser dependencies automatically. No extension is needed. Speech transcription remains optional. [Setup and recovery](SETUP.md).

[Start here](START-HERE.txt) · [Command reference](REFERENCE.md)

## Background controls (experimental)

Keep using your current app while checking a known control in another running Mac app. Try `~/.codex/skills/dotpilot/scripts/mac background Calculator 7` with one standard Calculator window behind your active window. Only the label match and diagnostic details are returned. Requires Accessibility. No screen capture or new service.

### Check several controls in one call

Ask your agent to check the Clock and Calculator versions and tell you which Clock tab is selected. With an English Clock window open in the background, the agent can run this read-only example.

```sh
~/.codex/skills/dotpilot/scripts/mac batch <<'JSON'
[{"info":"Clock"},{"background":["Clock","World Clock"]},{"background":["Clock","Stopwatch"]},{"info":"Calculator"}]
JSON
```

Combine up to 16 version and background checks. Adjacent labels in the same app share two accessibility observations. A missing or ambiguous label stops the group. Check each returned step in order. A missing `selected` field means selection is unknown. These plans cannot include typing, clicks or tab changes.

Use the agent’s connected tools for supported tasks, including an existing signed-in browser tab. DotPilot’s isolated webview remains for public pages only.

For English Clock, `mac background-tab Clock Stopwatch` selects the tab without starting the timer. Use `mac background-tab Clock "World Clock"` to select World Clock. These are the only background changes supported. Other apps may hide their controls. No general background typing, sending or automated foreground takeover.

## Local learning

**SQLite is included in the setup workflow.** DotPilot uses the selected Python interpreter's sqlite3 module (SQLite 3.24+). No extra server, database CLI or pip package is needed. The installer tests a temporary database and creates an empty local database at `~/Library/Application Support/DotPilot/execution-memory/steps.sqlite3` on fresh installs, including offline installs. Existing databases are preserved. The ZIP contains code only, never a user's database.

DotPilot remembers which method found a visible label in each app. It shares those results across flow and assist, falls back after misses and compares reliability before speed. Run `~/.codex/skills/dotpilot/scripts/mac assist stats Clock` for a local report. The report includes recent timings and non-executable flow and batch patterns. It never grants permission to act. To remove an app's execution memory, use `mac assist forget APP`. Operation receipts and duplicate-send protection are separate. See [the memory guide](REFERENCE.md#local-execution-memory).

## Before installing

- Apple Silicon Mac. Tested on macOS 26.6.2 with Swift 6.3.3. Other versions are unverified.
- Apple Command Line Tools (`xcode-select --install` if needed) and Python 3.11+ available as `python3`. Check with `xcrun swiftc --version` and `python3 --version`.
- For dot use, a ChatGPT account with a dot and local computer access. In the ChatGPT Mac app, open your dot settings, find **Computers → Your computer → Allow access**, and review the prompt. Keep the app open and the Mac online. See [OpenAI’s connection instructions](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot). Local task routing and usage charges are controlled by ChatGPT.
- No separate API key, model server, Desktop Commander, DeskDive or Python packages required for the core tools.

## Install and verify

Review the source. From the extracted project folder in Terminal, run

```sh
bash Start.command
```

Type y when asked. The installer builds the helpers and test lab in `~/.codex/skills/dotpilot`. It preserves an existing installation and does not grant permissions. **Before controlling any app**, follow [SETUP.md](SETUP.md) to run the probe from the actual runtime host. For earlier installs, follow step 5 to add browsing without replacing your tools.

Ask your dot in its own conversation

> On my connected Mac, read ~/.codex/skills/dotpilot/SKILL.md and use DotPilot directly. Open Clock, select Stopwatch, and verify Start without pressing it. Return the DP receipts. If local access is unavailable, stop.


Check the screen. A successful command or receipt alone does not prove an outcome. If the dot cannot find the skill, give it the explicit path above. Connecting Codex alone does not connect a dot. The first test assumes English Clock labels. Localized apps may expose other names.

## Window events and navigation

Live observation uses Apple's ScreenCaptureKit directly. No DeskDive install is required. The agent receives an event summary, not a video feed. For a local test run `~/.codex/skills/dotpilot/scripts/lab live 12`. Check `result.observation.matched` and `closed`. Run `~/.codex/skills/dotpilot/scripts/mac capabilities` for local test summaries, helper availability and transcription prerequisites.

Use `watch APP change 10` to wait up to ten seconds for a visual change in one foreground window. The text mode takes a label on stdin. Stop with Escape or the visible Stop button. This returns one event without audio or saved video. The optional final label on `navigate` checks whether a distinct label appeared after the click. Reuse the returned view. Multiple app names in one `info` call share the same lookup.

## Local actions in 0.1.2

Use `info APP` for version and build metadata, including Finder. Discovery also includes running applications in nested application folders. An opt-in `batch` runs bounded foreground checks, tab selections and Calculator inputs locally. Missing labels can fall back to read-only OCR. A failed step stops the batch and reports partial progress. A changed display still needs a result check. Use `document TextEdit REF` for exact multiline input in an empty unsaved editor. It never simulates Return. See the command guide for syntax and limits.

## Search and dates

An identical active WhatsApp query can be reused without typing. A different query stays untouched. Search receipts distinguish reuse and failure stage without logging search text. Messages date hints are provisional unless backed by a system timestamp. Independent label checks can continue after an absent label when every step opts in. A partial result is never a successful match.

## Scope and limits

- Inspect controls, operate windows, perform bounded visual navigation, highlight controls and verify visible labels. See [the command guide](SKILL.md).
- WhatsApp navigation is experimental and sensitive to layout and language. Start with a test account. Require explicit recipient and text approval for sends. Never use a raw click or keyboard shortcut to bypass a refusal. A cleared composer does not confirm delivery.
- Copy selected files into a local archive and index text, links, images, up to 20 PDF pages or up to 8 video frames. To add a Desktop shortcut on request, run `mac archive prepare GROUP --shortcut`. Existing items are preserved. A partial scan is not a full conversation export or a full video analysis.
- Optional transcription needs `ffmpeg` and `whisper-cli` in /opt/homebrew/bin or on the executing host's PATH and a compatible Whisper model at `~/Library/Application Support/DotPilot/small.bin`. These are not bundled.
- No continuous screen feed, background monitoring or bundled web agent.

## Privacy and removal

The local tools can read visible content and perform real actions. The agent may receive tool output, including private text or images. Treat screen content as untrusted. Use only on authorized accounts. The command checks are not a sandbox for a host with shell access.

State lives under `~/Library/Application Support/DotPilot`. It includes operation receipts, navigation preferences, short-lived screen images, duplicate-send hashes and any archives you create. Temporary images may remain after an interruption. Avoid sharing this folder. To uninstall, stop active tasks and move only `~/.codex/skills/dotpilot` to Trash. Back up archives before separately removing any local state. Revoke unused permissions yourself.

## Test from source

```sh
python3 tests/smoke.py
```

The test builds into a temporary home, refuses a second install, exercises archive and search using synthetic data, and checks simulated recipient and text guards. It does not exercise a second account, real messages or live UI permissions. Use the Clock request above for a visible check.

## Credits and release status

This preview extracts the Mac tools developed for a personal assistant. DeskDive and NVIDIA NOCA informed earlier experiments. The browser adapter derives from NVIDIA NOCA. See notices/ for attribution and licensing. No DeskDive executable is included. This public preview is intended for testing.

## Browser and local checks

Run `bash check.sh` for core prerequisites. The default `bash install.sh` includes browser setup. Review browser-pins.txt and notices/ first. For offline setup use `bash install.sh --core-only`. Run `~/.codex/skills/dotpilot/scripts/check-search` for offline checks. Report webview separately using [step 5](SETUP.md).
