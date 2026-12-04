# Loom script: Support Reply Assistant

Target length: 2.5 to 3 minutes. Three test emails: one approved as is, one edited, and one the assistant hands to a person. All three are from the tuning set and passed in the end-to-end tests on 2026-12-04.

## Before you record

- [ ] The Python service, n8n (started with `WEBHOOK_URL` set) and the Cloudflare tunnel are running, and the workflow is published.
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
> This is the support inbox for Fernhill Threads, a small clothing brand. Every reply means digging through policy docs or old emails, and the rules are easy to mix up: 30 days to return, 14 days for a price drop, 7 days to report damage. I built an assistant that drafts each reply from the store's own documents, and a person approves every one before it's sent.

### 2. A customer writes in (0:20 to 0:35)

**Screen:** the customer's Gmail. Send email 1, "Ripped jacket".

**Say:**
> Here's a customer whose jacket arrived ripped. I'll send that in.

**Cut the wait** until the Slack message appears.

### 3. The draft in Slack (0:35 to 1:10)

**Screen:** Slack. Point to the customer's email, the draft and the sources it used.

**Say:**
> A few seconds later, the draft is waiting in Slack. It found the damaged-package policy, so it asks for photos within 7 days of delivery. That's the rule that matters here, not the 30-day return window. Every fact in the draft is linked to the document it came from, so the reviewer can check it at a glance.

**Screen:** click Review. The form opens with the draft filled in. Choose Send as is and submit.

**Say:**
> It's right, so I send it as is.

### 4. The reply goes out (1:10 to 1:25)

**Screen:** the customer's Gmail. Open the thread and show the reply under the original email.

**Say:**
> The customer gets the reply in the same email thread, from the store's address. Nothing goes out unless a person presses Send.

### 5. Editing a draft (1:25 to 1:55)

**Screen:** send email 2, "Worn hoodie". Cut the wait. In Slack, click Review.

**Say:**
> This customer wants to return a hoodie they've worn. The draft says no, because returns must be unworn, and it points to the 1-year warranty in case there's a fault. I want a friendlier line, so I'll edit it right here.

**Screen:** add one sentence (for example, "If you'd like help finding a better fit, just reply and we'll suggest a size."), then Send.

**Say:**
> The edited version is what goes out. The system also records that I changed it, so the store can see how often drafts need fixing.

### 6. When it doesn't know (1:55 to 2:25)

**Screen:** send email 3, "Order status". Cut the wait. Show the Slack message (a note for the team, with no draft) and the "Needs a person" label in the store's inbox.

**Say:**
> Now a question the documents can't answer: where's my order? The assistant can't see live orders, so it doesn't guess. It labels the email "Needs a person" and posts a note to the team instead of a reply.

### 7. Results and close (2:25 to 2:50)

**Screen:** the store's inbox, or the case-study page if it's live by then.

**Say:**
> I tested it on 20 questions it had never seen. 19 replies were correct, none contained a made-up fact, and every question it couldn't answer went to a person. For a store getting about 40 emails a week, that's around 3 hours saved every week. The full write-up is in the case study.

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
