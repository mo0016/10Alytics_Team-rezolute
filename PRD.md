# CareLoop: Product Requirements Document

**Goal:** Help hospitals run more planned appointments with the resources they already have and prevent usable supplies from expiring. Before a coordinator postpones a session or requests a purchase, they should be able to answer: **Can we run it on the proposed date, what is missing, and who needs to act?**

## Problem

A hospital can have patients, staff and a room ready but still lack the supplies for a session. Another hospital may hold suitable stock it cannot use before expiry. When scheduling, stores and procurement teams plan separately, the shortage and the surplus can both go unnoticed.

## Users and scope

- **Regional operations lead:** uses recovery trends and peer comparisons to decide where to investigate.
- **Hospital coordinator:** proposes a dated session, confirms eligible demand and staff and room availability, and records whether it ran.
- **Stores and procurement leads:** check stock, protect reserves, compare transfers with purchases, and approve or decline requests.

The hackathon demonstration covers **two fictional hospitals, one procedure, one transferable non-drug consumable and one month**. It does not select patients, book appointments or place orders.

## Recovery and demand planning

- **Explain where to investigate.** Show how far a region’s elective wait remains above its own baseline. For a possible explanation such as vacancies, compare regions with similar starting waits in the same income group over the same years. Show the peer count, vacancy rates and change in waits. Say “worth investigating,” not “vacancies caused the delay.” If the pattern is weak or peers are too few, say so.
- **Flag pressure before it arrives.** Distinguish long elective waits from crowded intensive care units. Flag regions whose forecast next-quarter wait or average ICU occupancy exceeds an authority-set threshold. Show the forecast range and error on held-out quarters against carrying the last value forward. A flag prompts a local stock review, not an automatic order. Item quantities require local procedure demand, packs per procedure, approved capacity and stock available by the date of use.
- **Test uncertain demand.** For one item and delivery window, use Monte Carlo simulation to sample plausible procedure demand from local history, or from a coordinator’s labelled low, typical and high estimates. Compare purchase options against the same demand scenarios. Show the share of scenarios with a shortage, expected packs expiring and purchase cost. The coordinator chooses the acceptable shortage risk; if no option meets it within budget, show that rather than recommending excess stock.
- **Let hospitals use their own data.** Accept authorised, aggregate CSV uploads through published templates for activity, workforce and dated stock. Let the uploader map columns, units and periods, preview the result and correct missing fields or duplicate records. Apply the same checks and measures to compatible data. With quarterly waits alone, enable trend analysis but explain why ordering is unavailable. Keep uploads private to the hospital, separate from the synthetic demo, and allow deletion. Do not accept patient-identifiable records.

## Session decisions

1. **Open a local case.** A coordinator can start from a regional pressure flag or a known local shortage. Identify the hospital, procedure, item and proposed date. Missing local inputs stay marked as unknown.
2. **Check session readiness.** For a proposed date, check eligible demand, staff, room, budget and supplies. Show **Ready**, **Blocked** or **Needs information**, with the reason and the person responsible for the next action.
3. **Compare ways to cover a shortage.** Check suitable local stock first, using the earliest-expiring eligible packs. Compare an approved transfer with a purchase by quantity, arrival date, expiry and cost. Protect routine and emergency reserves at both sites. An offer is not a reservation; stock cannot be promised twice.
4. **Track the decision and outcome.** Keep the request, approval, receipt and session outcome together. Distinguish what was proposed from what was delivered, used or discarded. Export a short board brief with the comparison and its assumptions.
5. **Explain the case.** An optional AI assistant answers questions such as “What is blocking Thursday’s session?” using the case records. It can flag missing information and draft a request, but cannot approve a transfer, spend money or override a constraint. The workflow must work without chat.

## Success measures

| Question | Measure |
|---|---|
| Did the plan support more care? | Additional treatment slots supported versus the regular schedule; appointments actually completed reported separately. |
| Did it prevent unused-stock waste? | Packs projected to expire under each option; packs actually discarded on expiry reported separately. This is the primary **SDG 12.5** measure. |
| Was purchasing justified? | Packs purchased and incremental session, purchase and transfer costs. Fewer purchases alone do not prove less waste. |

## Acceptance example

A coordinator proposes ten Thursday appointments requiring one pack each. Six eligible packs are available locally after reserves. CareLoop shows a **four-pack shortfall** and compares an eligible transfer with buying four packs. If the transfer can only arrive on Friday, it cannot cover Thursday’s session. If a transfer is approved and received in time, those four packs are no longer available to another requester. The coordinator can then record whether the session ran and how many packs were used.

**Evidence boundary:** The official dataset describes fictional regions, not hospital schedules or stock. Label local demo inputs and outcomes as illustrative. A transfer is not proof of waste avoided, and a feasible session is not proof that a patient was treated.
