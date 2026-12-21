# DotPilot setup for humans and installation agents

**Installing is not controlling.** If Claude Code installs from Terminal but a ChatGPT dot will operate the Mac, run the control check from the dot. A successful Terminal check only establishes access through that launch path.

## 1. Install the core only

Use the intended Mac and its signed-in user. Confirm which app or agent will operate DotPilot. Do not install in a cloud shell, use sudo or change HOME. Read the installer first. From the extracted project folder run:

```sh
bash check.sh
```

If authorized to install and no previous copy exists, run:

```sh
bash install.sh
"$HOME/.codex/skills/dotpilot/scripts/check-search"
```

For an interactive install, run `bash Start.command` instead. A missing prerequisite, existing install or blocked app is a reason to stop and explain. Preserve existing files. **Already on 0.2.0?** Keep that installation. The checks below work on it too. Offline checks test synthetic data, never macOS approval.

## 2. Check the actual control host

For a ChatGPT dot, first connect the intended Mac under the dot's Computers settings. Keep the Mac online and unlocked. If you installed via another agent, give the user this prompt to paste into the dot:

> On my connected Mac, read ~/.codex/skills/dotpilot/SKILL.md. Run only "$HOME/.codex/skills/dotpilot/scripts/mac" probe directly from this dot. Report ok, at_login_window and the DP receipt or the exact error. Do not switch tools, open apps or change permissions.

For a terminal agent that will itself operate the Mac, run the same command in its usual terminal:

```sh
"$HOME/.codex/skills/dotpilot/scripts/mac" probe
```

| Result | Next step |
| --- | --- |
| No connected Mac or missing command | Check device access, installation path and user. Accessibility will not connect the dot. |
| `Accessibility` or `Mac accessibility access unavailable` | Follow step 3 for this specific host. |
| `ok: true` and `at_login_window: true` | Unlock the Mac, then check again. |
| `ok: true` and `at_login_window: false` | The control check passed for this route. Screen capture is still untested. |
| Other error | Report the exact redacted error. Do not guess that more permissions are needed. |

## 3. Accessibility — which app should I allow?

**The user must make this decision.** This gives an app broad control of the Mac, including the ability to interact with other apps. Only approve a trusted host you recognize.

1. Try the probe through the intended host. The check may return an error without a macOS prompt.
2. If macOS shows an accessibility alert, note the exact app name. Choose **Open System Settings** in that alert. Otherwise open **Apple menu → System Settings → Privacy & Security → Accessibility**.
3. Match the app to the process actually running your commands. These are candidates. macOS may attribute access differently across launch methods.

| Where you run DotPilot | Which entry to check |
| --- | --- |
| Claude Code in Terminal or iTerm2 | The terminal host, e.g. Terminal or iTerm, if macOS identifies it. |
| IDE integrated terminal | The IDE, e.g. Visual Studio Code, if identified. |
| A desktop agent or connected ChatGPT dot | The app or helper macOS identifies for that run. Terminal access alone proves nothing about the dot. |

4. Enable **only** the matching entry. If missing and you know the exact host, use **+**, select that app in Applications or Applications → Utilities, and click **Open**. If ownership is unclear, stop and report the launch method and alert name. Do not add every candidate, Python, or the app being controlled just to try them.
5. If prompted, quit and reopen the affected host after saving work. Reconnect the dot if necessary. Repeat the probe **using the same route**. Do not claim success until it passes. If it still fails, check whether the launch method changed. Do not reset privacy settings.

[Apple's Accessibility instructions](https://support.apple.com/guide/mac-help/mh43185/mac)

## 4. Screen capture is separate

Use this only for screenshots, visual fallback, OCR or live observation. Close private windows. With the user's approval, ask the intended agent to run a single local lab test:

```sh
"$HOME/.codex/skills/dotpilot/scripts/lab" live 15
```

It opens a synthetic window, observes one change and closes the lab. Look for a change in the displayed labels, zero send attempts and a closed lab. A timeout or `pixels_only` does not prove a permission problem.

If capture is denied, review **System Settings → Privacy & Security → Screen & System Audio Recording** (Screen Recording on some versions). Allow screen access only for the trusted host identified for this run. Audio-only permission cannot provide images. Reopen as requested and repeat only with permission. This lab does not require a microphone, Input Monitoring or Full Disk Access.

[Apple's screen recording instructions](https://support.apple.com/guide/mac-help/mchld6aa7d23/mac)

## 5. Optional features — report what was skipped

| Feature | Included in core? | What to do |
| --- | --- | --- |
| Mac controls, Clock, offline tests, live lab | Yes | Use the checks above. No browser extension or model download. |
| Public-page browsing via webview | Adapter code only | Optional separate install below. |
| Local speech transcription | Command only | Supply ffmpeg, whisper-cli and a compatible Whisper model separately. |

**Browser.** Inspect `scripts/mac capabilities` from the installed directory. The `web_environment` field checks for a Python executable only. An existing browser.py or Chrome installation alone does not mean webview works. If requested, review browser-pins.txt and install-browser.sh. Requires Google Chrome in /Applications and uv or Python 3.12. From the source directory run `bash install-browser.sh`. This downloads dependencies into a separate environment. It does not install a Chrome extension. Verify with a trusted public page only:

```sh
printf '%s' '{"url":"https://example.org"}' | "$HOME/.codex/skills/dotpilot/scripts/mac" webview
```

Look for a successful receipt and the expected title. Do not use private URLs or account sessions.

**Transcription.** These checks do not install anything. Run them through the intended host:

```sh
command -v ffmpeg
command -v whisper-cli
test -r "$HOME/Library/Application Support/DotPilot/small.bin" && echo "Model file present"
```

Missing tools or model affect transcription only. Verify separately on an approved sample before claiming it works.

## 6. Handoff

Report core installed or preserved, offline result, runtime host, Accessibility, screen capture, webview and transcription. Use **verified**, **blocked**, **not tested** or **skipped** for each. Include the next user action for any blocker. Never share unredacted logs. To revoke access later, turn off the same entries in Privacy & Security if they are no longer needed by that host.
