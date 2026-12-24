# Give Dot a memory for Mac tasks

After installation or an update, open your Dot in ChatGPT. Choose **Customize → Instructions**. Append the text below to your existing instructions and save. You can remove this paragraph later. DotPilot never edits your Dot settings.

```text
For Mac tasks, respect my explicit choices and permissions. Give no tool default priority. When paths compete, reuse comparable recent results or run ~/.codex/skills/dotpilot/scripts/mac route APP TASK PATH... once. Choose the fastest reliable option based on median verified completion time, successes, sample size and calls. Use judgment if timing is missing or tied. Calls alone do not prove speed. Use computer for native Computer Use, web for browser automation and native for DotPilot app controls.
If a tool cannot finish a step, check other authorized options. Verify the account and any partial effects before switching. Never repeat uncertain submissions or bypass a denial. Ask only for an unresolved choice, permission or blocker.
Keep the latest verified task or definite path failure in this chat. Prioritize a successful fallback. On the next ordinary DotPilot call, prefix the command after scripts/mac with --learn 'ID:APP:TASK:PATH:verified:MS:CALLS'. For a failed path followed by verified success use e.g. --learn 'ID:Zoom:schedule:connector>native:verified:-:-'. Replace ID with 12 random lowercase hex digits unique per run. Use a canonical app name and measured time to verification in milliseconds excluding user waits. For a fallback report only the successful path's metrics. Use - for unknowns and failed for a definite single-path failure. Skip uncertain outcomes and private content. Never call just to log.
```

## Check the setup

Ask Dot to check the installed versions of Clock and Calculator in one call without opening either app. The expected result is two versions and one local receipt. This checks local execution. A receipt alone cannot show that Dot used prior experience.

Local patterns and reported task outcomes are separate. A pending external result may be lost if the chat ends before another local call. [Path hints](REFERENCE.md#path-hints) explains how to inspect and clear history.
