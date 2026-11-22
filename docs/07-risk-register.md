# Risk Register

We kept this list for the whole project and updated it after each phase.
**Likelihood** and **Impact** are rated 1 (low) to 5 (high).
**Score = Likelihood × Impact.** A score of 12 or more is "high" and needed a
plan before we moved on.

| ID | Risk | Phase | L | I | Score | What we did (mitigation) | Status |
|---|---|---|---|---|---|---|---|
| RK-01 | We miss a hidden business rule and the new system behaves differently | 2–3 | 4 | 5 | **20** | Read every file, wrote the rules catalog (BR-01…BR-20), and ran the **real legacy code** with `LegacyProbe` to record golden answers. New system is tested against them. | Closed – 14 golden tests pass |
| RK-02 | Data is lost or changed when moving from `.dat` files to SQL | 5 | 3 | 5 | **15** | Migration runs in one transaction, checks every row, writes a report of every fix / rejection / warning, and refuses to run twice. Tested with sample data and a broken data set. | Closed |
| RK-03 | Fixing a legacy bug changes what customers pay | 4–5 | 3 | 4 | **12** | Kept odd-but-valid rules (1 point = $5, points on pre-discount subtotal). Only fixed clear bugs, each listed with a test (section 4.3). Ang Lee's `-1` conflict left as a **warning** instead of guessing. | Closed |
| RK-04 | Money rounding differs from legacy (`double` vs `Decimal`) | 4 | 3 | 3 | 9 | Round to cents, half-up, at each step. Golden tests compare to the cent. | Closed – all golden values match |
| RK-05 | Legacy tests cannot run (JUnit 4 not in repo) so we have no "before" safety net | 3 | 5 | 3 | **15** | Did not depend on them. Built our own characterization harness that compiles and runs the legacy classes directly. | Closed |
| RK-06 | Team members do not know Flask/SQLAlchemy well | 6 | 3 | 3 | 9 | Kept the stack small; each member owned one layer; code comments point back to the legacy code they replace. | Open – watch during demo prep |
| RK-07 | Moving from desktop to web makes the app need a server and network | 6 | 2 | 3 | 6 | Runs on one PC with `python run.py` and SQLite (no server to install), same as the old "one PC" setup. | Accepted |
| RK-08 | Security problems in a web app (session theft, form forgery) | 6 | 3 | 4 | **12** | Login on every page, salted password hashes, CSRF token on every form, signed session cookie. `POS_SECRET_KEY` must be set in real use. | Mitigated – secret key is a deployment step |
| RK-09 | Two tills selling the last item at the same time | 6 | 2 | 3 | 6 | `complete_sale` checks stock again right before saving, and the database `CHECK (quantity >= 0)` refuses negative stock. | Mitigated |
| RK-10 | Layers slowly get mixed again in future changes | 6 | 3 | 3 | 9 | `test_architecture.py` fails if a controller imports a repository or a service imports Flask. | Closed |
| RK-11 | Scope creep (adding features instead of reengineering) | All | 3 | 3 | 9 | Rule: "same features". Extras only when they protect data (saved receipts) or come from existing data (vendors). | Closed |
| RK-12 | Deadline (1 Dec 2026) is missed | All | 2 | 5 | 10 | Worked phase by phase with a commit after each one, so there is always a working version. | Open |
| RK-13 | Similarity checks flag our work | All | 1 | 5 | 5 | All code and documents written by the team for this project; legacy code kept separate in `legacy/`. | Accepted |
| RK-14 | Old migrated sales do not have price-paid / discount / cash data | 5 | 5 | 2 | 10 | Marked `is_migrated = true`; price set to current price; receipt page explains that old sales have less detail. | Accepted (legacy never saved it) |

## Heat map (at the start of the project)

| Likelihood \ Impact | 2 | 3 | 4 | 5 |
|---|---|---|---|---|
| **5** | RK-14 | RK-05 | | |
| **4** | | RK-04 | | RK-01 |
| **3** | | RK-06, RK-10, RK-11 | RK-03, RK-08 | RK-02 |
| **2** | | RK-07, RK-09 | | RK-12 |
| **1** | | | | RK-13 |
