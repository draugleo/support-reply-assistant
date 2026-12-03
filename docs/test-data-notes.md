# Test-data notes

Notes for writing the known-answer set. Not indexed: this file is never part of the corpus.

## Corpus so far

| Folder | Files | Status |
| --- | --- | --- |
| `corpus/policies/` | 12 | Done (2026-12-03) |
| `corpus/products/` | 0 | To do: about 25 product pages |
| `corpus/tickets/` | 0 | To do: about 200 past resolved tickets |

## Deliberate near-duplicates (retrieval traps)

These facts look alike, so vector search alone is likely to mix them up. Questions should target them.

| Topic | Fact | Look-alike |
| --- | --- | --- |
| 30-day windows | Returns and exchanges: 30 days from delivery | Wrong item: report within 30 days of delivery |
| 14-day windows | Price adjustment: 14 days from order date | Lost package: report within 14 days of latest estimated delivery |
| 7-day windows | Damaged in transit: report within 7 days of delivery | Late package: no tracking update for 7 business days |
| 48 hours | Wait 48 hours after a "delivered" scan | Declined payment: order held 48 hours |
| Canada | Return label: CAD 8 deducted | Shipping: CAD 12 flat, free from CAD 120 |
| Pilling | Normal wear (warranty) | Covered only within 60 days and over a large area |
| Final Sale | Cannot return or exchange | Still covered by the warranty for defects |
| Store credit | 10% bonus when chosen for a return | Gift cards: no expiry, no cash |
| Promo codes | Cannot be added after ordering | Can cancel within 1 hour and reorder with the code |

## Exact-match terms (where keyword search should help)

Afterpay, APO/FPO, PO box, CBSA, GST/HST, merino, inseam, fernhillthreads.com/returns, wholesale@, product names and SKUs (once product pages exist).

## Not covered by the corpus (for trick questions)

The correct answer to these is a handoff to a person, not an invented answer.

- Shipping to the UK, EU or Australia beyond "we do not ship to any other country"
- Custom embroidery, monogramming or personalisation
- Certification details (GOTS, Fair Trade) for the organic cotton
- Live order status ("where is my order #12345?"): needs order data, out of scope
- Price matching against other retailers beyond the one line in the policy
- Loyalty or rewards points (the store has no programme)
- In-person shopping or pickup (the policy only says there are no shops)
- Repairs after the warranty, beyond the tailor list
