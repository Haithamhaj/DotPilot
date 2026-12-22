# DotPilot

**DotPilot gives your proactive personal assistant extra tools for everyday tasks on your Mac.**

Keep working in the same conversation. Your assistant uses its existing connections first. When a task needs your Mac, DotPilot can help it write a WhatsApp draft, find an invoice in a local PDF or check whether a button is enabled.

Your assistant decides when to act and checks the outcome. DotPilot runs only when called. It does not schedule tasks or monitor your screen in the background.

**Mac preview 0.3.3** · [Download](https://github.com/Haithamhaj/DotPilot/releases/tag/v0.3.3) · [Install](SETUP.md) · [Update](SETUP.md#updates-and-recovery)

[Assistant compatibility](#assistant-compatibility) · [Ask a question or share an idea](https://github.com/Haithamhaj/DotPilot/discussions) · [Report a bug](https://github.com/Haithamhaj/DotPilot/issues/new) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)

## Write and send messages in WhatsApp for Mac

> In WhatsApp on my Mac, open my chat with myself. Write “The invoice is ready.” Leave a blank line, then sign it “Alex”. Leave it as a draft.

The draft should look like this in the chat editor.

```text
The invoice is ready.

Alex
```

DotPilot checks the active conversation and the empty message field before writing. It inserts the whole draft without pressing Return between lines, then reads it back to check the text, blank line and signature. Arabic and English can share the same message.

**You can also ask for a real send in one request.** Specify the recipient and message. The native `send` command checks the recipient, focused editor, complete draft and recent duplicates. If the app cannot confirm the recipient, the command stops. Keep WhatsApp in front during this task.

**What worked in testing** — A live Mac test sent a signed two-line message to a self-chat and verified that it appeared as outgoing. A separate run showed that the chat title can be visible before DotPilot can confirm the selected conversation. An outgoing message alone does not prove delivery.

## Find an invoice while you keep working

> I saved two supplier invoices in Downloads. Copy these two files into a collection called Purchases. Find invoice INV-247 and tell me which file contains it. Leave the originals alone.

Your assistant picks the files you named. DotPilot copies them into a local collection, checks the copies and indexes supported content. The assistant can then show the matching filename and text for you to verify. If a scan skips a file, the assistant should tell you what is missing. You can search the same collection again later.

Search matches text and filenames without regard to case. Word, Excel and PowerPoint files are copied and searchable by filename only. A PDF scan covers up to 20 pages. A video scan samples up to eight frames. Audio transcription needs separate tools.

## More tasks to try

| Request | What you get | Can you keep working? |
| --- | --- | --- |
| Check two installed app versions for a support ticket. | Version and build numbers in one response. | Yes. The apps can stay closed. |
| Is Export enabled in a background window? | Enabled, disabled or unknown after two checks. | Yes, when the app exposes a unique accessible button. |
| Check whether a known checkbox is on in an open background window. | Its state when the app exposes a readable value. | Yes. The check stops if it cannot verify the target. |
| Show me where to click in the current window. | A temporary visual guide. | Keep that window visible. |
| Tell me what changes in this window over the next ten seconds. | One event summary or a timeout. | Keep the app in front. |
| Open a tab and check whether Start is enabled. | One batch can select the tab and report the button state when the app exposes it. | The app comes to the front. |

For a signed-in website, your assistant can use its connected browser. DotPilot’s public web reader uses a separate Chrome session.

## Assistant compatibility

Your proactive assistant needs access to the Mac where DotPilot is installed and a way to run local commands and read the results. Test access from the assistant itself.

| Proactive assistant | Status | Evidence |
| --- | --- | --- |
| ChatGPT dot | Tested on Mac | A dot using a personalized installation with DotPilot 0.3.3 opened Timers in Clock and verified that Start was enabled without starting a timer. |
| Clue | Untested | Local command access and result handling still need verification. |
| Muse | Untested | Local command access and result handling still need verification. |

[Share a task you tried with your assistant](https://github.com/Haithamhaj/DotPilot/discussions). Include what worked and where it stopped. Leave out private messages and account details.

## Get started

You need an **Apple silicon Mac**, Apple Command Line Tools, Python 3.11 or later with SQLite, and an assistant that can run local commands. A ChatGPT dot needs access to this Mac. You can also run commands in Terminal. The core works without an API key, DeskDive or a separate model.

Give your assistant this request.

> Install DotPilot from https://github.com/Haithamhaj/DotPilot on this Mac. Follow AGENTS.md. Preserve any existing installation. Check the core and browser separately. Show me how to verify permissions from the assistant that will run it.

For manual installation, open Terminal in the extracted folder and run `bash Start.command`. The default setup includes the public web reader when Chrome is available and downloads its Python dependencies. [Setup](SETUP.md) also covers offline installation, [Accessibility](SETUP.md#accessibility), screen capture and removal.

After installation, try this read-only request.

> Use DotPilot on my Mac to tell me the installed versions of Safari and Calculator. Leave both apps as they are. Report anything you could not verify.

## What to trust

Each operation returns a receipt. Check the result and the evidence for each step. A receipt identifies a run. It cannot prove that a message arrived or that a search covered every file.

**A real send is possible.** Start with drafts. Use `send` for native messaging. It checks authorization, the recipient, the focused draft and recent duplicates. A general click on a Send button bypasses the recipient and duplicate checks. Your explicit request to send the specified text to a clear recipient is sufficient. Your assistant should ask if the recipient or content is unclear. DotPilot cannot enforce how a separate browser, connector or shell handles your accounts.

Your assistant may receive visible text, files or images through its tools. DotPilot stores receipts, local search preferences and archives under `~/Library/Application Support/DotPilot`. Keep this folder private. No always-on monitor runs.

## Project

[Command reference](REFERENCE.md) · [Code and tests](CONTRIBUTING.md) · [Upstream attribution](notices/NOTICE)

Haitham Hamadneh created DotPilot with AI assistance. DeskDive and NVIDIA NOCA informed the original experiments. The public browser adapter derives from NOCA. This independent project has no affiliation with Apple or OpenAI.

## License

You can use, modify and distribute original DotPilot code, including commercially, under the [MIT license](LICENSE). Keep the copyright and license notice with copies or substantial portions of the code.

The browser adapter derived from NVIDIA NOCA remains under [Apache 2.0](notices/LICENSE). See the [attribution](notices/NOTICE) and [third-party notices](notices/THIRD_PARTY_NOTICES.md) for the other components.
