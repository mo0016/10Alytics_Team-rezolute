# Team Rezolute: our plan for CareLoop

**We submit tomorrow, Sunday, 29 November 2026.** Today is for building and integrating; tomorrow is for proving the demo, packaging it and submitting. I’ll confirm the exact cutoff and timezone in the portal and share them with the team today. Our internal target is to upload at least two hours before that cutoff.

## The case I want us to demo

Can we run an extra treatment session without buying supplies we already have? Hospital A has staff, a room and ten eligible patients for a fictional Thursday session, but only six usable packs after reserves. We’ll compare buying four packs with accepting four from Hospital B. Change B’s delivery from Thursday morning to Friday and the transfer must stop counting toward Thursday’s session. Approving an offer is not receiving it, and neither proves a patient was treated.

That’s our scope: **two fictional hospitals, one procedure, one pack type and one month**. The [PRD](PRD.md) defines the requirements. Regional forecasts tell us where to investigate; local schedules, demand and stock tell us what to order.

## Our proposed stack

| Layer | What I propose | What belongs here |
|---|---|---|
| Web | React, TypeScript, Vite and Recharts | Recovery view, session board, supply options and the decision brief. The browser displays decisions; it does not calculate or approve stock commitments. |
| Backend | Python, FastAPI and Pydantic | Validate inputs and permissions. Use the same planning rules for the web interface, exports and assistant. |
| Storage | PostgreSQL | Cases, stock batches, offers, reservations, receipts and outcomes. Recheck and reserve stock in one transaction so two cases cannot claim the same packs. |
| Analysis and prediction | SQL, pandas, scikit-learn and NumPy | Reproducible summaries, separate wait and ICU forecasts, and seeded Monte Carlo demand scenarios. No separate model service. |
| Assistant and checks | One tool-using assistant; pytest for backend checks | The assistant can retrieve evidence, compare options and draft a request. It cannot approve or purchase. The demo must work with chat switched off. |

## Where our work goes

One repo, one frontend, one backend and one database. This is the **proposed** layout, not a list of folders we need to create before building.

```text
apps/web/                 React screens and charts
backend/careloop/
  datasets/               CSV mapping, validation and dataset versions
  evidence/               Recovery metrics, peer comparisons and forecasts
  planning/               Session checks and demand simulation
  operations/             Cases, offers, reservations, receipts and outcomes
  assistant/              Permission-checked tools and explanations
  api/                    FastAPI routes and access checks
backend/tests/            Data, planning and reservation tests
data/templates/           Aggregate upload formats
data/demo/                Fictional hospital cases and stock batches
reports/                  Board report, methods, deck and demo assets
PRD.md                    What the product must do
USERPLAN.md               Who owns delivery and when we submit
README.md                 How to run the app and access the public demo
```

We’ll keep real hospital uploads private and out of Git, accept only aggregate data, and allow deletion. Sharing a stock offer should never expose the donor’s full inventory. A waits-only upload unlocks trend analysis, not purchasing advice.

## Owners and first handoffs

| Lead | What I’m asking you to own | First handoff today |
|---|---|---|
| **Awwal: evidence and report** | Validate the five official CSVs, define upload templates and produce recovery and peer comparisons. Describe vacancies as a clue, not a proven cause. Own the board report. | Give Samuel the region-by-quarter table and Malik one verified chart with its units, filters and source. |
| **Samuel: prediction, simulation and assistant** | Evaluate waits and ICU occupancy separately on later quarters against the latest-value baseline. Compare purchasing options using identical demand samples; report shortage risk, expiry and cost. Connect the assistant to verified results. | Give Malik one forecast result with baseline error and one reproducible stock-option comparison. Flag weak model performance rather than promising an improvement. |
| **Malik: product, operations and deployment** | Own the case screen, upload flow, permissions, approval, receipt and outcome recording. Publish the demo and deployment instructions. | Give everyone the Thursday case inputs and the result format: status, missing quantity, reason and next owner. |

## From now to submission

| When | What we need to finish |
|---|---|
| **Today, Saturday 28 Nov: first handoff** | Agree on the Thursday case and the meanings of **Ready**, **Blocked** and **Needs information**. Confirm portal rules. Then build in parallel against those same inputs. |
| **Today, before we stop** | Join the evidence view to the local case. Walk through an on-time offer and a late one in the app. Check that simultaneous approvals cannot reserve the same four packs. Assign every unresolved demo blocker to one person. |
| **Tomorrow, Sunday 29 Nov: before the submission buffer** | Freeze features. Awwal finalises three to five quantified findings, methods and synthetic-data labels. Samuel checks model claims and simulation assumptions. Malik deploys and checks the public links while logged out. Rehearse and record the same case we tested. |
| **Submission buffer** | I’ll verify the portal fields, public repo and deployment README, app link, board report, pitch deck and demo video (10 MB maximum). Include all three names, submit and save the confirmation. If time tightens, stop polishing the UI and chat; don’t skip the upload checks. |

**What I want us to be able to defend:** which sessions the plan supports, what each option costs, and how many packs might expire. Show recorded completions and discards separately from projections. For SDG 12.5, transferring a pack is not the win; preventing unused-stock waste is.
