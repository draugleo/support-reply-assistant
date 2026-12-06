# Loom script: Support Reply Assistant

Target length: 2.5 to 3 minutes. Three test emails: one approved as is, one edited, and one the assistant hands to a person. All three are from the tuning set and passed in the end-to-end tests on 2026-12-04.

The lines are written the way you'd explain it to a friend. You don't need to read them word for word: keep the facts and numbers the same, and say the rest your own way.

## Before you record

- [ ] Start these three, each in its own terminal, and leave them open while you record. If one is down, the email fails with `ECONNREFUSED 127.0.0.1:8000` in Slack (the service) or the Review link shows Cloudflare Error 1033 (the tunnel).
  1. n8n, in PowerShell:
     ```powershell
     $env:N8N_LISTEN_ADDRESS = "127.0.0.1"
     $env:WEBHOOK_URL = "https://review.marloiemenchavez.com/"
     n8n start
     ```
     The first line keeps n8n reachable only from this PC; the second makes Slack links use the tunnel host. Check that the workflow is published.
  2. The Python service, from the repo folder: `.venv/Scripts/python -m uvicorn app:app --app-dir src --host 127.0.0.1 --port 8000`. Wait for `Uvicorn running on http://127.0.0.1:8000` (about 20 seconds, while it connects to Supabase).
  3. The Cloudflare tunnel: `cloudflared tunnel run support-review`. Wait for `Registered tunnel connection` lines.
- [ ] Send one throwaway test email and open its Review link from Slack before you start recording, to confirm all three are working.
- [ ] Review limit is back to 24 h.
- [ ] Open these tabs, in this order:
  1. The customer's Gmail (the second address), with a new email ready to write.
  2. The store's test inbox in Gmail.
  3. Slack, in the review channel.
- [ ] Hide anything private: close other Gmail threads or search the inbox down to the test emails, mute Slack notifications, and keep `.env`, the n8n editor and credentials off screen.
- [ ] Zoom the browser to about 125% so text reads on a small video.
- [ ] Gmail is checked once a minute. Plan to cut the waits in Loom's editor (Trim), or send each email about a minute before you need it.

## The three emails

| # | Subject | Body |
| --- | --- | --- |
| 1 | Ripped jacket | My package arrived three days ago and the jacket inside is ripped. What do I do? |
| 2 | Worn hoodie | Can I send back a hoodie I've worn once? It just doesn't look right on me. |
| 3 | Order status | Where is my order #48213? I ordered last Tuesday. |

## Script

### 1. The problem (0:00 to 0:20)

**Screen:** the store's test inbox.

**Say:**
> So this is the support inbox for Fernhill Threads. It's a small clothing brand. The annoying part is that every reply means digging through policy docs or old emails, and the rules are really easy to mix up: 30 days to return, 14 for a price drop, 7 to report damage. So I built an assistant that drafts the reply from the store's own documents, and a person still approves every one before it goes out.

### 2. A customer writes in (0:20 to 0:35)

**Screen:** the customer's Gmail. Send email 1, "Ripped jacket".

**Say:**
> Okay, let's pretend I'm a customer. My jacket just showed up ripped, so I'll send that in.

**Cut the wait** until the Slack message appears.

### 3. The draft in Slack (0:35 to 1:10)

**Screen:** Slack. Point to the customer's email, the draft and the sources it used.

**Say:**
> And a few seconds later, the draft's sitting in Slack. What I like is that it picked up the damaged-package policy, so it asks for photos within 7 days of delivery. That's the rule that actually matters here, not the 30-day return window. And see these sources? Every fact in the draft links back to the doc it came from, so whoever's reviewing can check it really quickly.

**Screen:** click Review. The form opens with the draft filled in. Choose Send as is and submit.

**Say:**
> Looks right to me, so I'll just send it as is.

### 4. The reply goes out (1:10 to 1:25)

**Screen:** the customer's Gmail. Open the thread and show the reply under the original email.

**Say:**
> And here's the customer's side. The reply lands in the same thread, from the store's address. Nothing goes out unless someone actually hits Send.

### 5. Editing a draft (1:25 to 1:55)

**Screen:** send email 2, "Worn hoodie". Cut the wait. In Slack, click Review.

**Say:**
> Let's try a trickier one. This customer wants to return a hoodie they've already worn. The draft says no, since returns have to be unworn, but it mentions the 1-year warranty in case something's actually wrong with it. I'd like it to sound a bit friendlier, so I'll just tweak it right here.

**Screen:** add one sentence (for example, "If you'd like help finding a better fit, just reply and we'll suggest a size."), then Send.

**Say:**
> So my edited version is what goes out. It also keeps track that I changed it, so the store can see how often the drafts need fixing.

### 6. When it doesn't know (1:55 to 2:25)

**Screen:** send email 3, "Order status". Cut the wait. Show the Slack message (a note for the team, with no draft) and the "Needs a person" label in the store's inbox.

**Say:**
> Now this is the part I care about most. "Where's my order?" The documents can't answer that, because the assistant can't see live orders. So instead of guessing, it labels the email "Needs a person" and drops a note for the team. No draft at all.

### 7. Results and close (2:25 to 2:50)

**Screen:** the store's inbox, or the case-study page if it's live by then.

**Say:**
> So how well does it actually work? I tested it on 20 questions it had never seen before. 19 of the replies were correct, none of them had a made-up fact, and every question it couldn't answer went to a person. For a store getting around 40 emails a week, that works out to about 3 hours saved every week. If you want the full details, it's all in the case study.

## Screenshots for the case study

Take these while recording, or right after. Crop each one to the part that matters.

1. The Slack message for "Ripped jacket": the email, the draft and its sources.
2. The review form with the draft filled in.
3. The sent reply in the customer's Gmail thread.
4. The "Order status" handoff: the Slack note and the "Needs a person" label.
5. Optional: the edited "Worn hoodie" reply beside the original draft.

## After recording

- Put the Loom share ID in `docs/case-study-log.md` under "Still to collect".
- Check the video for anything private (email addresses, other inbox messages, keys) before sharing it.
