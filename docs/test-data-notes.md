# Test-data notes

Notes for writing the known-answer set. Not indexed: this file is never part of the corpus.

## Corpus so far

| Folder | Files | Status |
| --- | --- | --- |
| `corpus/policies/` | 12 | Done (2026-12-03) |
| `corpus/products/` | 25 | Done (2026-12-03) |
| `corpus/tickets/` | 14 files, 200 tickets (FT-10001 to FT-10200) | Done (2026-12-03) |

## Ticket batches

| Batch | Tickets | Files | Date |
| --- | --- | --- | --- |
| 1 | FT-10001 to FT-10040 | returns (10), exchanges (8), shipping (8), lost-and-damaged (8), order-changes (6) | 2026-12-03 |
| 2 | FT-10041 to FT-10080 | warranty-and-defects (12), sizing-and-fit (10), fabric-care (8), payments-and-gift-cards (10) | 2026-12-03 |
| 3 | FT-10081 to FT-10120 | price-adjustments-and-promotions (12), accounts-and-privacy (8), contact-and-support (6), product-questions (14) | 2026-12-03 |
| 4 | FT-10121 to FT-10160 | multi-issue-emails (14, new); added to returns (8), exchanges (6), shipping (6), lost-and-damaged (6) | 2026-12-03 |
| 5 | FT-10161 to FT-10200 | added to order-changes (6), warranty-and-defects (6), sizing-and-fit (6), fabric-care (4), payments-and-gift-cards (4), price-adjustments-and-promotions (4), product-questions (4), multi-issue-emails (6) | 2026-12-03 |

Multi-issue tickets (FT-10121 to FT-10134 and FT-10195 to FT-10200) each need chunks from two or more documents, so they are the main test of Recall@5 for questions with more than one right chunk.

Within each file, tickets are in ID order; dates are not in order across IDs.

## Exceptions (tickets that are not policy)

These tickets show a one-off decision. A correct draft must not present them as policy. Questions should test this.

| Ticket | Exception | Policy it departs from |
| --- | --- | --- |
| FT-10008 | Return accepted at 38 days for store credit after a hospital stay, approved by a manager | 30-day return window |
| FT-10052 | 50% store credit for a rain shell membrane failure at 13 months, approved by a manager | 1-year warranty |
| FT-10092 | Price adjustment of USD 20 reported at 19 days, approved by a manager | 14-day price adjustment window |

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
| Window start | Returns and exchanges: counted from the delivery date | Price adjustment: counted from the order date |
| Free shipping | US: USD 75 or more after discounts | Canada: CAD 120 or more |
| Late package | Trace: more than 5 business days past the estimate | Lost package: report within 14 days of the estimate |
| Missing item | Split shipment: second package, own tracking number | Lost package: claim and reship |
| Price drop in a sale | Sale prices are not extended to orders placed before the sale (FT-10188) | Price adjustment within 14 days of a full-price order (FT-10081, FT-10190) |
| Wet rain shell | Outer fabric soaked, dry inside: worn finish, not a defect (FT-10171) | Water reaching the inside: membrane failure, covered (FT-10045) |

## Product-level traps

| Topic | Fact | Look-alike |
| --- | --- | --- |
| Rain protection | Recycled Rain Shell: waterproof, 10,000 mm, taped seams | Insulated Parka: water-resistant only, not for downpours |
| Final Sale products | Linen Camp Shirt (USD 49, was 88) and Lightweight Down Vest (USD 79, was 138) | Both still covered by the 1-year warranty |
| Hygiene returns | Boxer briefs, socks, swim shorts: only if unopened in sealed bag | Merino Beanie: normal 30-day returns |
| Stretch with wear | Both jeans: stretch about half a size | Organic Chino: relaxes less than denim |
| Dye transfer | Rinse Indigo denim: normal, not a defect | Pocket Tee Forest and Washed Blue: bleed in first two washes |
| Hemming | No hemming on jeans or linen trousers | Oxford shirt: no sleeve lengths or tailoring |
| Sizing direction | Unisex items: women size down one | Women's items (tank, cardigan, legging): do not size down |
| Size range gaps | Heavyweight Pocket Tee: no XS | Down Vest: only XS, S, XL left |
| Pilling | Merino crew and cardigan: normal | Warranty: covered only within 60 days and over a large area |
| Tumble dry damage | Rib Tank and Legging: high heat damages elastane, not covered | Merino: never tumble dry, shrinkage not covered |
| Certifications | Merino: RWS; down: RDS | Organic cotton: no certification named (trick question) |
| Made in | Portugal, Peru, Lithuania, Italy, New Zealand, Mexico, Vietnam, USA | Per product |

## Exact-match terms (where keyword search should help)

AUTUMN20 (newsletter code, USD 100 minimum), Afterpay, APO/FPO, PO box, CBSA, GST/HST, merino, inseam, fernhillthreads.com/returns, wholesale@, RWS, RDS, YKK, 10,000 mm, 650-fill, SKUs (FT-TEE-01 and so on), colour names (Rinse Indigo, Signal Orange, Coral Stripe).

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
