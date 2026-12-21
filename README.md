# DotPilot

DotPilot gives your AI assistant a way to finish tasks on your Mac when its connected tools cannot. It can check a control in a running app, search files you selected, or watch a window for a specific change. It reports what it verified and where it stopped.

**Mac preview 0.3.0** · [Download](https://github.com/Haithamhaj/DotPilot/releases/tag/v0.3.0) · [Install](SETUP.md) · [Update](SETUP.md#updates-and-recovery)

## Find a receipt while you keep working

> I saved two supplier invoices in Downloads. Copy these two files into a collection called Purchases. Find invoice INV-247 and tell me which file contains it. Leave the originals alone.

Your assistant picks the files you named. DotPilot copies them into a local collection, checks the copies and indexes supported content. The assistant can then show the matching filename and text for you to verify. If a scan skips a file, the assistant should tell you what is missing. You can search the same collection again later.

This works with selected files on your Mac. A PDF scan covers up to 20 pages. A video scan samples up to eight frames. Audio transcription needs separate tools.

## What you can ask

| Request | What you get | Can you keep working? |
| --- | --- | --- |
| Check two installed app versions for a support ticket. | Version and build numbers in one response. | Yes. The apps can stay closed. |
| Check whether a known checkbox is on in an open background window. | Its state when the app exposes a readable value. | Yes. The check stops if it cannot verify the target. |
| Show me where to click in the current window. | A temporary visual guide. | Keep that window visible. |
| Tell me what changes in this window over the next ten seconds. | One event summary or a timeout. | Keep the app in front. |
| Prepare a multiline WhatsApp draft for my review. | A checked draft when the conversation and empty editor can be verified. | This needs the app in front. |

Your assistant chooses how to do the work. For email it can use a connected mailbox. For a website where you are signed in it can use its own connected browser. DotPilot handles the remaining local steps. Its public web reader runs in a separate Chrome session.

## Get started

You need an **Apple silicon Mac**, Apple Command Line Tools, Python 3.11 or later with SQLite, and an assistant that can run local commands. A ChatGPT dot needs access to this Mac. You can also run commands in Terminal. The core works without an API key, DeskDive or a separate model.

Give your installation agent this request.

> Install DotPilot from https://github.com/Haithamhaj/DotPilot on this Mac. Follow AGENTS.md. Preserve any existing installation. Check the core and browser separately. Show me how to verify permissions from the assistant that will run it.

For manual installation, open Terminal in the extracted folder and run `bash Start.command`. The default setup includes the public web reader when Chrome is available and downloads its Python dependencies. [Setup](SETUP.md) also covers offline installation, [Accessibility](SETUP.md#accessibility), screen capture and removal.

After installation, try this read-only request.

> Use DotPilot on my Mac to tell me the installed versions of Safari and Calculator. Leave both apps as they are. Report anything you could not verify.

## What to trust

Each operation returns a receipt. Check the result and the evidence for each step. A receipt identifies a run. It cannot prove that a message arrived or that a search covered every file.

**A real send is possible.** Start with drafts. The native send command checks the authorization flag, recipient, focused draft and recent duplicates. Your assistant must obtain your approval for the exact recipient and text. DotPilot cannot enforce how a separate browser, connector or shell handles your accounts.

Your assistant may receive visible text, files or images through its tools. DotPilot stores receipts, local search preferences and archives under `~/Library/Application Support/DotPilot`. Keep this folder private. No always-on monitor runs.

## Project

[Command reference](REFERENCE.md) · [Code and tests](CONTRIBUTING.md) · [Upstream attribution](notices/NOTICE)

Haitham Hamadneh created DotPilot with assistance from OpenAI Codex. DeskDive and NVIDIA NOCA informed the original experiments. The public browser adapter derives from NOCA. This independent project has no affiliation with Apple or OpenAI.
