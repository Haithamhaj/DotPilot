# Set up DotPilot on your Mac

DotPilot installs local commands for OpenAI Dot. Run the permission check from the app that will control your Mac. The installer may use a different app.

Tested locally on Apple silicon with macOS 26.6.2 and Swift 6.3.3. Other configurations need verification. You need Python 3.11 or later with SQLite 3.24 or later and Apple Command Line Tools.

## 1. Install DotPilot with browsing

Use the intended Mac and its signed-in user. Confirm which app or agent will operate DotPilot. Do not install in a cloud shell, use sudo or change HOME. Review install.sh, install-browser.sh, browser-pins.txt and notices/ first. The default install downloads web dependencies. Use bash install.sh --core-only only if the user wants to skip web setup. From the extracted project folder run:

```sh
bash check.sh
```

Check for the SQLite read/write success line. The check uses a temporary file with the same interpreter selected by install.sh. If all candidates fail, check temporary storage and install a Python 3.11+ distribution with sqlite3 support. Installing a standalone SQLite CLI does not fix a missing Python module. Do not install a package named sqlite3 via pip.

If authorized to install and no previous copy exists, run:

```sh
bash install.sh
"$HOME/.codex/skills/dotpilot/scripts/check-search"
```

For interactive setup run `bash Start.command` instead. Existing core detected? Keep it, run the offline check and continue with step 5 for browsing. A missing core prerequisite blocks installation. A browser warning leaves the core installed and returns exit 0. Check the browser separately. Offline checks use synthetic data and cannot verify macOS permissions.

Run `"$HOME/.codex/skills/dotpilot/scripts/mac" capabilities` after setup and report `memory_initialized`. This flag checks file presence. For a fresh install, expect true even before the first lookup. Keep existing data in place. Never upload the database.

## 2. Check the actual control host

For a ChatGPT dot, connect your Mac under Computers in the dot settings. See [OpenAI’s connection guide](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot). Keep the Mac online and unlocked. If you installed via another agent, give the user this prompt to paste into the dot:

> On my connected Mac, read ~/.codex/skills/dotpilot/SKILL.md. Run only "$HOME/.codex/skills/dotpilot/scripts/mac" probe directly from this dot. Report ok, at_login_window and the DP receipt or the exact error. Do not switch tools, open apps or change permissions.

For a terminal agent that will itself operate the Mac, run the same command in its usual terminal:

```sh
"$HOME/.codex/skills/dotpilot/scripts/mac" probe
```

| Result | Next step |
| --- | --- |
| No connected Mac or missing command | Check device access, installation path and user. Accessibility will not connect Dot. |
| `Accessibility` or `Mac accessibility access unavailable` | Follow step 3 for this specific host. |
| `ok: true` and `at_login_window: true` | Unlock the Mac, then check again. |
| `ok: true` and `at_login_window: false` | The control check passed for this route. Screen capture is still untested. |
| Other error | Report the exact redacted error. Do not guess that more permissions are needed. |

<a id="accessibility"></a>

## 3. Choose the app for Accessibility

Accessibility lets the approved app control other apps on your Mac. You decide which host to trust. Only approve a trusted host you recognize.

1. Try the probe through the intended host. The check may return an error without a macOS prompt.
2. If macOS shows an accessibility alert, note the exact app name. Choose **Open System Settings** in that alert. Otherwise open **Apple menu → System Settings → Privacy & Security → Accessibility**.
3. Match the app to the process actually running your commands. These are candidates. macOS may attribute access differently across launch methods.

| Where you run DotPilot | Which entry to check |
| --- | --- |
| Manual test in Terminal or iTerm2 | The terminal host, e.g. Terminal or iTerm, if macOS identifies it. |
| OpenAI Dot connected to this Mac | The app or helper macOS identifies for that run. Terminal access alone proves nothing about Dot. |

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

## 5. Verify browsing and report optional transcription

| Feature | Default setup | What to do |
| --- | --- | --- |
| Mac controls, Clock, offline tests, live lab | Yes | Use the checks above. No browser extension or model download. |
| Public-page browsing via webview | Automatic with Chrome | Check the page title below. |
| Local speech transcription | Command only | Supply ffmpeg, whisper-cli and a compatible Whisper model separately. |

**Browser.** The default installer runs install-browser.sh. It uses Google Chrome in /Applications and a private Python 3.12 environment in `~/Library/Application Support/DotPilot/web/env`. Setup uses uv or python3.12. If neither is available it bootstraps temporary uv. uv may download a user-local Python. No Chrome extension, account or existing tabs are needed. Webview uses a disposable profile and Chrome's mock keychain for public pages only. Never enter credentials. If a Keychain dialog appears, choose Cancel, stop the test and report it. Never reset a keychain for setup.

The unidecode fallback warning is informational. Do not add packages for it.

- If Chrome is missing, offer to install it with permission. Never install it silently.
- For an earlier DotPilot installation with no web environment, or after fixing a blocker, run `bash install-browser.sh` from this release folder only. Preserve any existing environment. If its import check fails, report the error without deleting it.
- Run the public test below after setup when network access is allowed. A successful import or `web_environment` flag alone does not verify browsing. If offline, mark webview untested.

```sh
printf '%s' '{"url":"https://example.org"}' | "$HOME/.codex/skills/dotpilot/scripts/mac" webview
```

Look for a successful receipt and the expected title. Do not use private URLs or account sessions.

**Transcription.** These checks do not install anything. Run them through the intended host:

```sh
"$HOME/.codex/skills/dotpilot/scripts/mac" capabilities
test -x /opt/homebrew/bin/ffmpeg || command -v ffmpeg
test -x /opt/homebrew/bin/whisper-cli || command -v whisper-cli
test -r "$HOME/Library/Application Support/DotPilot/small.bin" && echo "Model file present"
```

Missing tools or model affect transcription only. Verify separately on an approved sample before claiming it works.

## 6. Handoff

Report core installed or preserved, offline result, runtime host, Accessibility, screen capture, webview and transcription. Use **verified**, **blocked**, **not tested** or **skipped** for each. Include the next user action for any blocker. Never share unredacted logs. To revoke access later, turn off the same entries in Privacy & Security if they are no longer needed by that host.

## Optional Dot instructions

[Copy the suggested instructions](DOT-INSTRUCTIONS.md) into your Dot to enable feedback about other tools. Keep your existing preferences. A Mac install or update cannot change these account settings.

## Updates and recovery

Run only on the intended Mac while DotPilot and the lab are idle. Use a fresh checkout of the official repository for older installs. No sudo or background agent. If the user has edited the installed code, explain that edits remain in the backup and are not merged.

For versions before 0.2.6 run these commands from the new source folder. Do not run install.sh over a previous install.

```sh
bash update.sh check-update
bash update.sh update
```

Starting with 0.2.6 use the installed commands directly.

```sh
M="$HOME/.codex/skills/dotpilot/scripts/mac"
"$M" check-update
"$M" update
```

Run update only on request. It checks the official GitHub releases, including numbered previews, verifies the ZIP against GitHub's SHA-256 digest, and builds the core in a temporary home. It tests before and after swapping code. Existing browser dependencies are reused. It does not install missing add-ons or change permissions. If the final checks fail it swaps back. Verify the returned version and backup path. Re-read the installed SKILL.md after a change.

For an explicitly requested downgrade, run `"$M" rollback` or `bash update.sh rollback` from the current source folder. Rollback works offline with a tested older backup. It restores code, not a snapshot of personal data. After returning to a version before 0.2.6 use the source-folder commands next time. Backups stay under `~/Library/Application Support/DotPilot/update-backups`. Treat backups as private. Do not manually delete the active installation if an update fails.

## Removal

Stop active tasks. Move only `~/.codex/skills/dotpilot` to Trash. Review archives and backups in `~/Library/Application Support/DotPilot` before removing any local data. Temporary screenshots may remain after an interrupted run. Revoke host permissions you no longer need.
