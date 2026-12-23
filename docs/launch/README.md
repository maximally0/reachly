# Reachly launch kit

**Private review materials for 0.2.0.** This folder contains draft copy and a recording made in a separate fictional workspace. It contains no live prospect, mailbox or customer information. The graphics use the supplied sky artwork. Confirm the necessary rights and publication approval before posting anything. Add a destination only when an approved public build exists.

![Reachly’s sky artwork above a sample workspace](readme.jpg)

## Choose the asset

| Use | File | Description for readers who cannot see it |
| --- | --- | --- |
| Product tour | [MP4](reachly-tour.mp4) and [WebVTT](reachly-tour.vtt) | A 67-second silent, captioned walk through the Meridian demo. The operator checks evidence, edits and approves a draft, confirms a simulation, handles a reply and opens a workflow and report. |
| Repository header | [1600 × 635](readme.jpg) | Reachly’s paper plane crosses a blue sky above a fictional workspace. |
| Link preview | [1200 × 630](reachly-social.jpg) | A preview of the sample pipeline and inbox, with the Reachly wordmark. |
| Square post | [1080 × 1080](reachly-square.jpg) | A square crop of the sample workspace and Reachly’s sky. |
| Mobile | [Overview](mobile-overview.webp), [profile](mobile-profile.webp), [workflows](mobile-workflows.webp) | The demo on a phone-width browser, including a company brief and workflow controls. |
| Product screenshots | [Twelve desktop views](../../public/screens/) | Use the captions below. Identify the sample workspace next to any crop that omits the Demo indicator. |

A suggested six-image sequence is **Overview → Discover → Profile → Drafts → Workflows → Inbox**. Show the original source before the suggested draft. Keep the simulation label visible whenever a message or metric is on screen.

## Short demo script

| Time | What to show | Suggested narration |
| --- | --- | --- |
| 0–4s | Welcome | Open Reachly and try the sample workspace. You won’t need a mailbox or a key. |
| 4–11s | Discover | Describe the companies you’re looking for. Here we’re looking for small immigration practices. |
| 11–17s | Match | Open the reasons behind a match. Save one practice to a list. |
| 17–21s | Profile | Read the company brief and open the source behind it. |
| 21–27s | Contact | Find a possible contact. Check the address separately. |
| 27–31s | Contact basis | Record why you’re allowed to contact this person. |
| 31–38s | Draft | Read the message, change the wording and approve that version. |
| 38–43s | Campaign | Choose the mailbox and review the timing. |
| 43–50s | Preflight | Check who’s included. Type the confirmation to simulate a send. |
| 50–57s | Inbox | Record a reply. Open the conversation and check the follow-up history. |
| 57–63s | Workflow | Save the sequence as a workflow with a human review step. |
| 63–67s | Report | See what happened in the sample workspace. |

## Draft copy

- [Product listing and maker comment](product-hunt.md)
- [Show HN](show-hn.md)
- [Technical announcement](technical.md)
- [Open-source launch post](launch-post.md)

## Rebuild the media locally

Build the interface. Start a disposable server with `uv run --locked python tests/browser_server.py 7796`. From a second terminal use Chrome, Node 22 and FFmpeg with libx264.

```sh
BASE_URL=http://127.0.0.1:7796 FULL=1 INSPECT_DIR=.cache/production node scripts/inspect.mjs
node scripts/launch-art.mjs
node scripts/record-demo.mjs
```

On Windows set `$env:BASE_URL`, `$env:FULL` and `$env:INSPECT_DIR` first. Use `FFMPEG` for an alternate executable path. Inspect the material before replacing anything in a public build. If the images change, rebuild the interface and restart the server to refresh the cached script policy. The recorder captures actual browser interactions in the demo and edits for timing. It does not benchmark job duration.
