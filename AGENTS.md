# Installing DotPilot for a user

For an update request follow Updates and recovery in SETUP.md. Use the existing mac update command when supported. For older installs run bash update.sh update from the current official source. Never remove the old install or overwrite personal state. Only run rollback when requested.

Read [SETUP.md](SETUP.md) first. Follow its default installation including webview, host verification and handoff steps. Ask who will actually run DotPilot if unclear. Never assume the installer and runtime host are the same. If the dot will run it, give the user the exact dot probe prompt in step 2. A terminal probe cannot verify a different host.

Run bash install.sh once for a new install. Verify the Python SQLite read/write check and local memory initialization using SETUP.md. Do not download an example database. Check for browser warnings even on exit 0. For existing installations preserve the core and follow step 5. Report a verified page title or a blocker. Never grant permissions, reset macOS privacy settings or install optional dependencies on the user's behalf without authorization. The user must approve macOS permissions personally. Do not use real accounts or messages as installation tests. Keep existing installations intact. Report skipped features and unverified access explicitly.
