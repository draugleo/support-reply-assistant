# n8n workflow: Gmail in, Slack review, Gmail reply out

`support-reply-assistant.workflow.json` is the Phase 6 workflow. It runs in a self-hosted n8n on the same PC as the Python service, so n8n calls the service at `http://127.0.0.1:8000` and the service is never exposed to the internet.

## What it does

| Step | Node | Kind |
| --- | --- | --- |
| A new email arrives in the support inbox (polled every minute, unread, not from the store itself) | New support email | fixed rule |
| Start a separate run of this workflow for each email, without waiting for it, so one email's pending review never holds up another | Each email, Start a run for this email, One email | fixed rule |
| Drop auto-replies, no-reply senders and empty bodies; cut the quoted thread | Prepare email | fixed rule |
| Retrieve, rerank and draft a cited reply or a handoff; write the run log | Draft reply (`POST /answer`) | AI step |
| Reply or handoff? | Reply or handoff? | fixed rule |
| Post the draft and its sources to Slack; the reviewer opens a form, edits if needed, and chooses Send or Reject (24 h limit) | Ask reviewer in Slack | person |
| Record the decision; the service decides approved (unchanged) or edited, and refuses an empty reply | Record review (`POST /runs/{id}/review`) | fixed rule |
| Send the approved text as a reply in the customer's Gmail thread, then record the sent message | Send reply, Record sent | fixed rule |
| Rejected or timed out: label the email Needs a person and say so in Slack | Label: needs a person, Post: not sent | fixed rule |
| Handoff: record it, label the email, post the agent note to Slack | Record handoff, Label..., Post handoff | fixed rule |
| The service fails or refuses a review: alert in Slack, the email stays unanswered for a person | Alert: not answered | fixed rule |

Nothing reaches the customer unless a person chose Send in the form.

## Setup (once)

1. **Service.** Start it and leave it running:
   `.venv/Scripts/python -m uvicorn app:app --app-dir src --host 127.0.0.1 --port 8000`
   On start it creates the `runs` table (`src/runs.sql`) if missing.
2. **Slack.** Create a channel `#support-replies`. In n8n, add a *Slack API* credential with a bot token that has `chat:write`, and invite the bot to the channel (`/invite @your-bot`).
3. **Gmail.** Use a test inbox, not a personal one. In n8n, add a *Gmail OAuth2* credential (Google Cloud OAuth client, redirect URL `http://localhost:5678/rest/oauth2-credential/callback`, Gmail API enabled). In Gmail, create the label **Needs a person**.
4. **Service key.** In n8n, add a *Header Auth* credential named `Support API key`: name `X-API-Key`, value = `ANSWER_API_KEY` from `.env`.
5. **Import.** n8n > Workflows > Import from file > this JSON. Then:
   - pick the Gmail credential on New support email, Send reply and both Label nodes;
   - pick the Slack credential on the Slack nodes;
   - pick `Support API key` on Draft reply, Record review, Record sent and Record handoff;
   - in both Label nodes, replace `REPLACE_WITH_NEEDS_A_PERSON_LABEL_ID` by choosing **Needs a person** from the list.
6. **Review links from any device (Cloudflare Tunnel).** Without this, the Slack "Review draft" button opens `localhost`, which only works on this PC.
   ```
   winget install Cloudflare.cloudflared
   cloudflared tunnel login                         # browser: pick the zone
   cloudflared tunnel create support-review
   cloudflared tunnel route dns support-review review.<your-domain>
   ```
   Copy `cloudflared-config.example.yml` to `%USERPROFILE%\.cloudflared\config.yml`, fill in the tunnel ID and hostname, and run `cloudflared tunnel run support-review`. Start n8n from PowerShell like this:
   ```powershell
   $env:N8N_LISTEN_ADDRESS = "127.0.0.1"
   $env:WEBHOOK_URL = "https://review.<your-domain>/"
   n8n start
   ```
   `WEBHOOK_URL` makes the links n8n puts in Slack use the tunnel host. `N8N_LISTEN_ADDRESS` keeps n8n off your local network: without it n8n listens on every network connection, and on a Wi-Fi set as Public, Windows Firewall lets other devices on the same Wi-Fi reach the editor. Both lines must use the `$env:` form, in the same window as `n8n start`; Command Prompt's `set NAME=value` does not pass the setting to n8n from PowerShell. To check, `netstat -ano | findstr :5678` should show `127.0.0.1:5678` and no `0.0.0.0:5678`. The tunnel passes only `/webhook-waiting/...`, the signed per-review form links; the n8n editor and the Python service return 404 from outside.
7. Activate the workflow.

## End-to-end test

Send these from another address to the test inbox (all from the tuning set; the held-out 20 stay unused until Phase 7):

| # | Email (subject / body) | Expected | Reviewer does |
| --- | --- | --- | --- |
| 1 | Ripped jacket / My package arrived three days ago and the jacket inside is ripped. What do I do? (Q11) | reply | Send unchanged |
| 2 | Worn hoodie / Can I send back a hoodie I've worn once? It just doesn't look right on me. (Q41) | reply | Edit, then Send |
| 3 | Wrong size / I was sent the wrong size. It was delivered three weeks ago but I only opened the box today. Is it too late? (Q13) | reply | Reject |
| 4 | Order status / Where is my order #48213? I ordered last Tuesday. (Q54) | handoff | nothing (labelled, posted) |
| 5 | Material / What is FT-OUT-02 made of, and where is it made? (Q35) | reply (SKU resolved) | Send unchanged |
| 6 | Let one review sit past the limit (set it to 2 minutes for the test) | reply | nothing: timed out, labelled |

Then check the run log: `.venv/Scripts/python src/runs_report.py --since <date>`.

## Run log

Every `/answer` call writes one row to `runs`: the email, the decision, the draft, the 5 sources with rerank scores, citations, tokens and drafting time. The review adds the action (`approved`, `edited`, `rejected`, `handed_off`, `timed_out`), the final text, its similarity to the draft, the reviewer's note and the sent Gmail message ID. A repeat of the same Gmail message returns the stored draft instead of drafting again.

## Known limits

- Each email makes two Voyage calls (embed and rerank). A Voyage account without a payment method has a very low rate limit, and each rate-limited call waits 65 s before retrying, so a few emails at once can push drafting past the 120 s limit on Draft reply. Add a payment method in the Voyage dashboard first.

- The Slack message is plain mrkdwn in one block (about 2800 characters); a long email is cut in the message, but the form holds the full draft.
- A run with no recorded review shows as `awaiting review` in `runs_report.py`; check those by hand.
- n8n's Gmail trigger polls once a minute, so drafting starts up to a minute after an email arrives, and drafting itself takes about 10 to 15 seconds.
- Customer text goes into Slack as is; Slack mrkdwn could misread `<...|...>` link syntax typed in an email.
