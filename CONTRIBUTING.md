# Working on DotPilot

DotPilot helps proactive personal assistants complete everyday tasks on a Mac. Conversation, planning and tool selection belong to that assistant. Keep contributions focused on local Mac operations and the evidence they return.

Start with a real task. Check what the assistant can already do. Identify a missing capability or a measurable improvement in accuracy, elapsed time, cost or user effort. Prefer combining existing commands before adding a new one.

Describe the expected result and what you observed. Separate local execution time from the full time to answer. Report cost savings only when measured. Remove names, private text, file paths and tokens from reports.

## Share your work

Ask questions, suggest improvements or show what you built in [Discussions](https://github.com/Haithamhaj/DotPilot/discussions). For a bug, [open an issue](https://github.com/Haithamhaj/DotPilot/issues/new) with your macOS version, the steps and the result.

To contribute code, fork the repository, make your change on a branch and open a pull request against `main`. Include the checks you ran. Small fixes are welcome.

## Find the right code

| Area | Start here |
| --- | --- |
| CLI routing and receipt fields | `scripts/pilot.py` |
| Application discovery, window identity and controls | `scripts/dotpilot/desktop.py`, `controls.py`, `src/driver.swift` |
| Background plans and results | `scripts/actions.py`, `scripts/dotpilot/monitor.py`, `src/background.swift` |
| Recipient binding, draft checks and duplicate protection | `scripts/dotpilot/messaging.py` |
| Navigation and search | `scripts/dotpilot/navigation.py`, `search.py`, `src/sidebar.swift` |
| Visual evidence and window events | `scripts/dotpilot/visual.py`, `src/visual.swift`, `src/watch.swift` |
| Lookup history and multi-step observations | `scripts/dotpilot/memory.py`, `flow.py` |
| Files and media | `scripts/archive.py`, `scripts/dotpilot/media.py`, `src/media.swift` |
| Installation and recovery | `install.sh`, `scripts/update.py` |

## Run the offline checks

Use an Apple silicon Mac with the prerequisites in [SETUP.md](SETUP.md).

```sh
bash check.sh
python3 tests/update.py
python3 tests/smoke.py
```

The smoke test builds a temporary installation. It runs Python guard tests and the Swift self-tests. No signed-in accounts or live messages are required. Update tests simulate checksum failures, swaps and rollback. CI runs these checks on macOS.

## Verify a real window

For an optional read-only integration check, use the installed build. Leave one English Clock window open behind Terminal. Keep Terminal in front. Run `python3 tests/background_live.py`. The script checks independent control labels, grouped results and a deliberately missing second label. It does not open apps, change tabs or grant permissions. Report the macOS version and the outcome separately from offline results.

Keep native control checks in Swift and planning in Python. Validate the entire plan before acting. Return stable error codes without raw labels. Test failures as well as success. Keep send operations separate from general input and batch operations.
