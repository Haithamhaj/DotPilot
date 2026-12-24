# Development memory

Read this before changing an existing route. Check the last working sequence, reproduce the failure, then compare one change at a time. Keep entries short. Record the version, starting state, evidence, timing boundary and decision. Omit names, queries, screenshots, message text and private identifiers.

## 2026-12-22 · WhatsApp for Mac 26.46.72 · macOS 26.6.2

### What worked

- The live self-chat run completed in 78.9 seconds from request to reply on ChatGPT build 45005. The saved verifier matches ef76164. A row action failed. The assistant inspected the UI, pressed a control, verified the target, drafted, checked the draft and sent once. This run did not use globalsearch. A later pre-update run also failed self verification.
- On build 46709, default local execution hit sandbox denials for WindowServer and the system permission service. The host accepted individual Auto-review requests for a probe, a background read and four WhatsApp operations. This does not establish a permanent grant or prove that the update caused the change.
- The post-update run took 57.5 seconds to reach a refused target check. Open, globalsearch, list and target took 5.17 seconds locally. No selection command occurred between list and target. This was an incomplete task. Do not infer an end-to-end slowdown or attribute the remaining time to review alone.

### Reproduction and comparison

- With the original search still open, both drivers exposed two selected matches for the same self label, a GenericElement and a StaticText sharing parent and bounds. Both verifiers rejected every snapshot. After closing that test search, both accepted a single selected StaticText on all four fresh snapshots. Matching geometry alone cannot prove identity.
- Compared the saved sidebar binary against 5383edc on the same Mac and host, with the self conversation already open. Started each run from empty, closed search. Used five paired queries across four variants in alternating order. Local sidebar times in milliseconds follow.

| Pair | Earlier | Updated |
| --- | ---: | ---: |
| 1 | 6561 | 3315 |
| 2 | 6590 | 3232 |
| 3 | 6645 | 3483 |
| 4 | 6593 | 3403 |
| 5 | 6741 | 3457 |

Both confirmed input in all five runs each. Neither proved a matching search result. Median time fell from 6593 to 3403 ms. Both verifiers accepted the already open self chat during and after all ten fresh searches. The original ambiguity did not recur. No drafting or sending in this comparison. This measures local search, not a Dot turn or recipient navigation.

### Decision

Keep the updated search and the unique-selection check. Do not infer the recipient from a search result or merge nodes by geometry. On recurrence, test closing only an assistant-owned search and revalidating the same panel, title, selection and composer before any write. Never clear a user query. Stop on unresolved ambiguity. The recovery is a candidate, not an implemented automation.

Use existing batch and flow for supported observations. Neither currently implements the full messaging sequence. Search history adjusts polling by app version. It cannot verify a recipient. Compare full task times only with the same starting state, tool path and successful endpoint.

### Follow-up · Self selection recovery

One unprompted-route test reached an ambiguous target at 114.1 seconds. Dot used the picker and visual navigation. No global search, draft or send occurred. The sidebar was closed and two selected elements shared the same label, parent and bounds. A manually opened and closed empty search restored unique selection in that live state.

Target now tries one recovery. A fresh search opened by the tool can be closed after live checks of the window, focus and exact search stamp. Otherwise, only the specific mirrored pair with an empty composer can trigger a blank search cycle from a closed sidebar. A matching pair triggers a refresh only. A fresh, unique selection and all normal target checks must still pass. No automatic submission or replay.

A wrong stamp was refused on the live app. A matching test search closed. A synthetic initial duplicate followed by real sidebar refresh and live recipient verification passed. The final change has not been tested in a second full messaging run.

### Live follow-up on 44ed30b

One natural request, no coaching. Dot opened the app and verified the self target with search_closed=true at 50.1 seconds. Draft failed. A second target check succeeded without a refresh. Explicit focus failed at 79.5 seconds. Dot reported an empty composer and no message. No send operation appeared. Five local calls totaled 5.652 seconds. The final reply was observed by 91 seconds.

Keep the recipient check. Investigate editor focus after sidebar recovery. The current focus check requires the original traversal index, role and focused flag in a new snapshot. The error does not distinguish which condition failed. Compare these observations without recording content before changing behavior.

### Existing focus routes after sidebar recovery

The successful ef76164 draft used the same AX focus check as 44ed30b. Receipts establish a press before target, but do not identify its exact control. Re-pressing the selected self row failed to restore focus. AX reported success while the verified empty TextArea kept its index and role and stayed unfocused on two reads.

The existing native click focused the editor in two live checks, including one immediately after an empty search refresh. Each check used a temporary AX hit test against the verified self composer before clicking, then rechecked the recipient, empty editor and focus. No writing or sending. No automatic fallback installed. If integrating, bind the hit to the exact current composer, use at most one click, then revalidate before any typing.

### Draft focus fallback on WhatsApp for Mac

When the AX focus request returns success but focus stays on an AXGroup, draft can now click the verified empty editor once. The driver checks the active window, editor identity, bounds and exact hit. The draft path checks the recipient and empty focused editor again before typing. Generic focus and send are unchanged.

The staged driver clicked once in the live self-chat and the draft path reverified focus. The test stopped before accepting text and blocked native writes. The same driver and focus logic were installed for the personal assistant. Both offline suites passed 15 groups. A second live run stopped before the click when another app took focus. No full assistant or send test in this change.

### Paired live self-chat test after dd002d7

Dot received one natural request per route, native first. On the Mac it rejected a mismatched title, navigated, recovered selection with search_closed=true, drafted, checked the draft and invoked send once at 118.7 seconds. Dot reported Sent after the 125.4-second list check. Twelve local operations totaled 14.49 seconds. Draft success alone cannot establish whether the fallback click ran.

On Chrome, Dot reported one WhatsApp Web message marked Read and three browser calls totaling 15.8 seconds. The reply was observed by 58 seconds. One sequential pair with different starting states does not establish general speed or cost. Prefer an existing authorized web session when suitable, and respect explicit native requests.

### Local follow-up on dd002d7 · 2026-12-22

- Prefer prepare for an open, empty native chat. It combines target, draft and checkdraft in one invocation. The synthetic suite passed 17 groups on the isolated install and personal copy, including a changed recipient, window, occupied composer and edited text. No new live send or end-to-end speed measurement.
- Use route only for competing paths. The previous pair supplies one verified observation per path on the personal Mac. Compare calls only because timing boundaries differ. External outcomes need explicit feedback. The public install starts empty.
- With 50,000 unrelated synthetic rows, SQLite used path_lookup. Median lookup was 0.392 ms over 300 reads and median local CLI time was 180.5 ms over 15 launches. The sample reply took 48 bytes including newline. This excludes remote invocation and model time. SQLite also selected focus_recent for the native focus hint.

### Learning during ordinary calls · 2026-12-22 · after 6d2f500

- Keep local step patterns separate from task outcomes. A repeated prepare can teach a draft hint only. A failed sequence suppresses the hint until two fresh successes. A pending external observation needs the assistant to pass the same event ID once on the next ordinary call. No background monitoring.
- Both copies passed 18 offline groups. With temporary homes, six synthetic reports attached to real Clock version reads produced three distinct samples. A repeated version lookup generated an info hint. Malformed feedback left the read intact. No messaging or personal history used.
- Six paired local Clock reads per copy had median times without and with feedback of 279.9 and 247.7 ms on the separate copy and 231.5 and 238.1 ms on the personal copy. The variation exceeds any clear effect. No full agent task or token measurement.

### Paired alternatives · 2026-12-24 · after af31260

A failed connector and verified alternative now share a quoted payload and one deduplication ID. Keep unknown metrics null. Both copies passed 19 offline groups. The personal CLI with a temporary home selected native for a synthetic scheduling fallback. The initial connector became eligible again after a later verified success in the fixture. No live meeting was created or added to history. An independent live agent run remains unmeasured.

### Timing-based path hints · 2026-12-24 · after 4ab33f7

The old ranking put quiet paths first and broke ties by path order. Compare eligible paths by median verified elapsed time and return compact evidence to Dot. Keep explicit busy mode and recent failure handling. Both copies passed 20 groups. With an isolated personal home, reversing synthetic Computer Use and local times (200 vs 800 ms) reversed the recommendation. Real WhatsApp send history had call counts but no comparable timings. No winner or measured speedup. No live submission.
