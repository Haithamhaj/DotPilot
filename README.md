# DotPilot

**Local Mac controls for a connected ChatGPT dot** · v0.2.0 preview
Created by **Haitham Hamadneh**, with development assistance from OpenAI Codex.

Ask your dot to open Clock, select Stopwatch and check that Start is visible. DotPilot gives it a local command for each action and a way to inspect the result. The dot plans the steps. This independent project is unaffiliated with OpenAI or Apple.

[Start here](START-HERE.txt) · [Command reference](REFERENCE.md)

## Before installing

- Apple Silicon Mac. Tested on macOS 26.6.2 with Swift 6.3.3. Other versions are unverified.
- Apple Command Line Tools (`xcode-select --install` if needed) and Python 3.11+ available as `python3`. Check with `xcrun swiftc --version` and `python3 --version`.
- For dot use, a ChatGPT account with a dot and local computer access. In the ChatGPT Mac app, open your dot settings, find **Computers → Your computer → Allow access**, and review the prompt. Keep the app open and the Mac online. See [OpenAI’s connection instructions](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot). Local task routing and usage charges are controlled by ChatGPT.
- No separate API key, model server, Desktop Commander, DeskDive or Python packages required for the core tools.

## Install and verify

Review the source. From the extracted project folder in Terminal, run

```sh
bash Start.command
"$HOME/.codex/skills/dotpilot/scripts/mac" probe
```

Type y when asked. The installer builds six Swift helpers and a local two-window lab locally. It installs only into `~/.codex/skills/dotpilot` and refuses to replace an existing installation. It does not grant permissions or start a service. For the first run, use macOS System Settings → Privacy & Security. Review Accessibility for the process running the tools. Screen & System Audio Recording access is needed for screen capture and OCR. The terminal and your dot can have different access. Grant access only to a host you recognize. Restart that host if macOS requests it.

Ask your dot in its own conversation

> On my connected Mac, read ~/.codex/skills/dotpilot/SKILL.md and use DotPilot directly. Open Clock, select Stopwatch, and verify Start without pressing it. Return the DP receipts. If local access is unavailable, stop.


Check the screen. A successful command or receipt alone does not prove an outcome. If the dot cannot find the skill, give it the explicit path above. Connecting Codex alone does not connect a dot. The first test assumes English Clock labels. Localized apps may expose other names.

## Window events and navigation in 0.2.0

Use `watch APP change 10` to wait up to ten seconds for a visual change in one foreground window. The text mode takes a label on stdin. Stop with Escape or the visible Stop button. This returns one event without audio or saved video. The optional final label on `navigate` checks whether a distinct label appeared after the click. Reuse the returned view. Multiple app names in one `info` call share the same lookup.

## Local actions in 0.1.2

Use `info APP` for version and build metadata, including Finder. Discovery also includes running applications in nested application folders. An opt-in `batch` runs bounded foreground checks, tab selections and Calculator inputs locally. Missing labels can fall back to read-only OCR. A failed step stops the batch and reports partial progress. A changed display still needs a result check. Use `document TextEdit REF` for exact multiline input in an empty unsaved editor. It never simulates Return. See the command guide for syntax and limits.

## Search and dates

An identical active WhatsApp query can be reused without typing. A different query stays untouched. Search receipts distinguish reuse and failure stage without logging search text. Messages date hints are provisional unless backed by a system timestamp. Independent label checks can continue after an absent label when every step opts in. A partial result is never a successful match.

## Scope and limits

- Inspect controls, operate windows, perform bounded visual navigation, highlight controls and verify visible labels. See [the command guide](SKILL.md).
- WhatsApp navigation is experimental and sensitive to layout and language. Start with a test account. Require explicit recipient and text approval for sends. Never use a raw click or keyboard shortcut to bypass a refusal. A cleared composer does not confirm delivery.
- Copy selected files into a local archive and index text, links, images, up to 20 PDF pages or up to 8 video frames. A partial scan is not a full conversation export or a full video analysis.
- Optional transcription needs `ffmpeg` and `whisper-cli` on the executing host's PATH and a compatible Whisper model at `~/Library/Application Support/DotPilot/small.bin`. These are not bundled.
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

This preview extracts the Mac tools developed for a personal assistant. DeskDive and NVIDIA NOCA informed earlier experiments. The optional browser adapter derives from NVIDIA NOCA. See notices/ for attribution and licensing. No DeskDive executable is included. This is a private review candidate pending a licensing decision and a second-user trial.

## Optional browser and local checks

Run `bash check.sh` for prerequisites. After installation run `~/.codex/skills/dotpilot/scripts/check-search` for isolated offline tests. The optional `bash install-browser.sh` uses Chrome and uv or Python 3.12 to install dependencies in a separate environment. Review browser-pins.txt and notices/ first. Use trusted public HTTPS pages only. Do not install it for the basic trial.
