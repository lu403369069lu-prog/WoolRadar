# WoolRadar

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**WoolRadar tracks developer-tool offers, free API credits and grants — and
only marks them usable when first-hand evidence proves it.** Vendor claims
stay *pending*; dead offers stay visible. Fail-closed, always.


### Quick start: the verified offers page

```bash
# from the repo root — no dependencies, any static server works
python3 -m http.server 8000
# open http://localhost:8000/  (index.html reads offers.json)
```

`offers.json` is the public example dataset: each offer carries its amount,
expiry date, verification status (`verified` / `pending` / `dead`) and the
evidence behind that status. The page separates historical first-hand testing
from official terms, account decisions, and unverified sources. Private or
login-gated records are explicitly labeled; a public reference link is not
necessarily the evidence itself. It supports combined text, status, source,
category and expiry filters, plus per-record evidence freshness. Evidence more than seven UTC calendar days old is tagged for re-check without deleting history. Known deadlines are enforced at display time;
the exact time is shown when sourced, otherwise the date-only cutoff is
the end of the UTC day, not a promise of availability.

To add or update an offer, fill the six structured metadata fields
(`source_type`, `source_access`, `evidence_date`, `category`, `deadline_at`,
`deadline_source`) plus the basic `expires_at` date field: `expires_at` is
the date-only expiry (YYYY-MM-DD or null), and an exact `deadline_at` must
fall on that same UTC date and be paired with `deadline_source`. Use null
for an unknown date or exact deadline; use
`pending` until there is first-hand evidence. Keep dead records. Run:

```bash
python3 scripts/validate_offers.py offers.json
python3 scripts/render_offers.py
python3 scripts/render_offers.py --check
node --test scripts/test_offer_status.cjs
python3 scripts/test_structured_offers.py
```

The HTML fallback is generated from the same public dataset and never says
a historical claim is currently available. If a JSON fetch fails or drops
history, the embedded snapshot remains visible. No new account verification
is implied by this UI change. See [Dot's change record](docs/DOT-20261228-002.md).

### Stage a public-source offer batch

Use `scripts/intake_offers.py` with a signed-off review packet containing the
current offers.json SHA-256, review date, and candidates. Only pending, official
public-source entries with documented value of at least USD 100 are accepted.
The reviewed value `value_usd` and `value_basis` are carried into newly staged records; they are nominal values, not realized balances. The explicit reviewed-host list is an operator assertion, not automated proof
of vendor identity. Duplicate identities and likely same-source campaigns
require review; the tool never rewrites historical records or publishes.

```bash
python3 scripts/intake_offers.py --base offers.json --packet review.json \
  --output candidate.json --receipt intake-receipt.json \
  --trusted-host example.com
python3 scripts/test_intake_offers.py
```

See [intake record and packet example](docs/DOT-20261228-003.md). Validate,
review and regenerate the HTML before a supervised deployment.

![WoolRadar verified offers page](offers-page.svg)

**WoolRadar** is an MIT-licensed **research-resource & technology-offer intelligence tracker** paired with a **deterministic, fail-closed multi-agent acceptance relay**.

WoolRadar tracks technology offers, developer/research grants, and engineering-resource announcements while enforcing strict, reproducible verification gates over agent-authored changes before any candidate can claim formal or native acceptance.

---

## Key Capabilities

- **Research-Resource & Offer Intelligence Tracking**: Collects, normalizes, deduplicates, and triages technology offers and research-resource announcements (with strict campaign URL canonicalization, tracker stripping, SQLite WAL durability, and monotonic delivery fencing).
- **Fail-Closed Acceptance Relay (`.github/relay/`)**: Coordinates multi-family regression checks across disposable checkouts:
  - Rejects silent false positives—tests that exit `0` with `skipped` or `expectedFailure` cases, zero executed tests, or mismatched run contexts are recorded as `FORMAL_CHECK_FAILED_OR_BLOCKED`.
  - Separates formal subset checks (`FORMAL_SUBSET_PASS_NATIVE_PENDING`) from native OS / live business acceptance (`strictly_complete=false` until native gates pass).
  - Enforces **idempotent receipt persistence**: replaying an already-processed receipt leaves the queue cursor, state revision, and append-only `history.jsonl` ledger unchanged.
- **Unprivileged Evaluation vs. Isolated State Persistence**: Evaluation runs without write credentials on disposable checkouts; receipt persistence writes strictly to an isolated state branch rather than mutating `main`.

---

## Repository Architecture & Audit Trail Design

WoolRadar intentionally separates the verification control plane on `main` from candidate source trees, live checkpoint ledgers, and historical audit PRs:

```text
WoolRadar/
├── .github/
│   ├── relay/                  # Fail-closed acceptance worker, integration gate, queue & unit tests
│   └── workflows/              # Unprivileged PR acceptance & relay verification workflows
├── coordination/               # Multi-agent handoff protocols & checkpoint schemas
├── docs/                       # Dated DOT review records & design notes
├── examples/
│   └── relay_demo.py           # Zero-dependency offline verification demo (synthetic git fixture)
├── scripts/                    # Offer validation, rendering, intake & health-check tooling
├── index.html                  # Public catalogue page (reads offers.json)
├── offer-status.js             # Offer status/expiry logic shared by page & tests
├── offers.json                 # Public example offer dataset
├── AGENTS.md                   # Agent collaboration rules for this repository
├── CONTRIBUTING.md             # Evidence rules for screening & submitting offers
├── HANDOFF.md                  # Operational handoff & relay architecture notes
└── LICENSE                     # MIT License
```

- **`main` branch**: Hosts the durable verification & receipt-replay relay (`.github/relay/worker.py`, `.github/relay/integration_gate.py`, `.github/relay/queue.json`), relay unit tests, and the offline executable demo (`examples/relay_demo.py`).
- **Isolated candidate & state branches**: Candidate application snapshots and regression fixtures live on dedicated branches (with durable relay receipts persisted append-only to `chatgpt/actions-live-state-v1-20261018`) so automated evaluation never overwrites `main`.
- **Why ~110 Historical PRs Remain Open**: The open pull requests in this repository are **SHA-pinned historical relay & audit evidence** (covering the 19 historical verification families tracked in [Issue #40](https://github.com/lu403369069lu-prog/WoolRadar/issues/40) and Wave 1–4 hardening slices; see [`HANDOFF.md`](./HANDOFF.md)). By repository policy, historical candidate PRs are preserved open rather than auto-merged or bulk-closed so human reviewers and deterministic batch runners can inspect and replay exact commit trees reproducibly.

---

## Quickstart & Verification

### 1. Run the relay demo offline

You need Git and Python 3.9 or later. From the directory containing this README:

```bash
python3 -B examples/relay_demo.py
```

The demo creates a temporary source repository and runs two small test fixtures through WoolRadar's actual relay. The first runs successfully. The second exits with code zero because its only test was skipped, so the relay records a failed or blocked formal check. Both results are stored in the local receipt history. Reprocessing the same receipt leaves the history and queue cursor unchanged.

Look for these outcomes in the output:

```text
WR-H01  FORMAL_SUBSET_PASS_NATIVE_PENDING
WR-H02  FORMAL_CHECK_FAILED_OR_BLOCKED
DEMO_OK
```

The demo uses synthetic fixtures. It requires no accounts, network services or local WoolRadar installation. A successful formal check leaves native and business acceptance pending. The demo does not run a live collection task or send notifications.

The demo was verified against the [MIT-licensed relay worker](https://github.com/lu403369069lu-prog/WoolRadar/blob/a3e5058543b62cb3c5af8047487648a98e228446/.github/relay/worker.py) at commit `a3e50585`.

### 2. Run the relay unit test suite

```bash
python3 -B -m unittest discover -s .github/relay -p 'test_*.py' -v
```

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how offers are screened and
verified before they are added, and for the review rules contributors
follow. Muse (li's personal agent) helps maintain documentation and
information accuracy in this repository.

## License

Original work in this repository is licensed under the [MIT License](./LICENSE).
Maintainers: lu403369069lu-prog, UncleSamBL

### Read-only evidence health report

```bash
python3 scripts/report_offer_health.py offers.json --at 2026-12-28T00:00:00Z
python3 scripts/test_report_offer_health.py
```

Use an explicit time zone; the report flags records needing re-check and
known deadlines, without changing records or asserting that a claim is active.


### Value and prioritization

The optional pair `value_usd` / `value_basis` stores a reviewed advertised
amount, usage equivalent, conditional approval credit, maximum reviewed grant,
or subscription value. It is never parsed from marketing prose or assumed to
be cash. Legacy records without a reviewed number remain unranked. Threshold
and value-basis filters exclude dead/expired records and unknown values; value
sort is explicitly nominal, not entitlement or probability of approval.

```bash
python3 scripts/test_value_offers.py
node --test scripts/test_offer_status.cjs
```

See [Dot's review](docs/DOT-20261228-005.md).


### Review existing public records without losing history

`scripts/review_existing_offers.py` stages reviewed changes with an exact
base SHA-256 and individual canonical record hashes (sorted JSON keys,
UTF-8). Supported actions are `refresh_public_terms` (only pending,
public, official-source records; cannot alter an established deadline or
promote a claim) and `close_known_deadline` (only at or after the recorded
exact cutoff, or UTC day-end for a date-only deadline). Dead records cannot
be reopened. The receipt includes complete old/new record objects and hashes.

```bash
python3 scripts/review_existing_offers.py --help
python3 scripts/test_review_existing_offers.py
python3 scripts/report_offer_health.py offers.json --at 2026-12-28T00:00:00Z --fail-unresolved-expiry
```

Review packets must be prepared from actual reviewed evidence. The tool
writes distinct candidate and receipt files only. It does not automatically
refresh, close, or publish a record. See [DOT-006](docs/DOT-20261228-006.md).

The existing Offers validation workflow now checks health daily (09:17 Beijing,
best effort), including exact intraday expiry. It only reads data and runs
tests; it does not edit offers, generate claims or post messages.

### Claim route and card requirement

Optional paired `claim_route` and `card_requirement` metadata separate the
published application path from account eligibility. Use the combination of
benefit category, minimum value, route and card filters to narrow the catalogue.
"No card in published terms" does not rule out other conditions, an existing
paid subscription, future billing, or geographic/account restrictions. Unknown
is not treated as no-card. Expired/dead entries remain in history.

Reviewed public intake accepts the pair when both are supplied; receipts include
the two fields. A refresh of an already annotated record requires both fields
again, based on actual source review, so old card terms cannot be silently kept.
Older records can omit them. See [DOT-010](docs/DOT-20261228-010.md).

### Prepare a public shortlist
Select filters, then choose **Prepare public shortlist**. Copy the readonly
text into a review workflow. The export is intentionally narrower than the
visual catalogue: only recent, still-pending public official sources with a
reviewed nominal value of at least US$100. It excludes private/login-gated
records, historical first-hand claims, dead/expired entries and stale evidence.
It includes conditions, deadline and source date. It is not approval to claim,
sign up or pay; no automatic network submission or clipboard read/write.

### Prepare an evidence review queue (no network or publication)
`scripts/plan_public_reviews.py` reads the current catalogue and
`scripts/public-source-watch.json` and emits a bounded list of official
public pending sources requiring review. It records actual input/record hashes
for later reviewed changes, and separates exact cutoff from UTC date-only
fallback. Registry dates are operator re-check targets, not offer deadlines. The CLI also prints a separate bounded source-hold recheck queue from public-candidate-holds.json; a due date never releases a hold, and held rows never enter the candidate or automatic liveness queue.

```bash
python3 scripts/plan_public_reviews.py offers.json --watch scripts/public-source-watch.json --at 2026-12-28T04:00:00Z
python3 scripts/test_plan_public_reviews.py
```

The existing daily validation prints this queue without fetching providers or
mutating records. The actual source must be re-read before editing evidence
dates or taking any action. See [DOT-014](docs/DOT-20261228-014.md).

### Public applicant prerequisite screening

```sh
python3 scripts/screen_public_applicants.py offers.json --registry scripts/public-applicant-routes.json --at 2026-12-28T04:13:00Z
```

This is a **read-only public prerequisite grouping**, not an eligibility
decision or account check. Explicit personal-project and independent research
routes are distinct from startup, established OSS, business email, team and
institutional routes. A changed record hash becomes unreviewed, and stale,
expired, private, login-gated or unvalued entries never enter the screen.
No signup, application or payment is performed.

The public page also has an **Applicant** filter. The personal group includes
ordinary-account routes and explicitly independent project or research routes;
it intentionally does not include an existing paid subscription or a team
whose solo eligibility is uncertain. The browser uses the registry resolved
at static build time, and matches the entire currently loaded record to the
reviewed snapshot. A changed, unreviewed, expired, stale or nonpublic record
cannot inherit an independent applicant label. The public shortlist uses the
same filter. This is public prerequisite evidence, never account approval.

Quick links for reviewing public prerequisites without repeating filter setup.
Use the page’s **Jump to results / 跳到结果** link to skip the long filter panel
and land before the qualification disclosures and result count. This does not change the current filters or establish eligibility. Return to quick views
using the reverse link; no query or search state is exported by these anchors.
The first three separate the stricter mainstream API screen from broader
historical and research benefits:

- [Strict mainstream API public-terms candidates / 御三家严格候选](https://lu403369069lu-prog.github.io/WoolRadar/?view=core-candidate)
- [Strict API evidence missing — not a recommendation / 待核](https://lu403369069lu-prog.github.io/WoolRadar/?view=core-unverified)
- [Strict API documented mismatch — not a recommendation / 不符合](https://lu403369069lu-prog.github.io/WoolRadar/?view=core-excluded)
- [Personal or independent, no card in published terms](https://lu403369069lu-prog.github.io/WoolRadar/?view=personal-no-card)
- [Independent projects](https://lu403369069lu-prog.github.io/WoolRadar/?view=individual-project)
- [Independent research](https://lu403369069lu-prog.github.io/WoolRadar/?view=independent-research)
- [Open-source projects and maintainers](https://lu403369069lu-prog.github.io/WoolRadar/?view=oss)
- [Bootstrapped product review — independent eligibility not established](https://lu403369069lu-prog.github.io/WoolRadar/?view=bootstrapped)
- [Broad model API — not strict eligibility](https://lu403369069lu-prog.github.io/WoolRadar/?view=model-api)
- [Third-party Codex setup documentation — not runtime-tested](https://lu403369069lu-prog.github.io/WoolRadar/?view=codex-docs)
- [Responses API documentation — not runtime-tested](https://lu403369069lu-prog.github.io/WoolRadar/?view=responses-docs)
- [Mandatory training data sharing](https://lu403369069lu-prog.github.io/WoolRadar/?view=sharing-required)
- [Known deadline within seven days](https://lu403369069lu-prog.github.io/WoolRadar/?view=soon)

The strict candidate view requires all five reviewed dimensions: individual
without a company, no passport, mainland API supported, genuine OpenAI /
Anthropic / Google upstream model, and at least USD 100 in general model
API credit. It is still only a public-terms assessment; not account approval,
credit issuance, or a live model test. No card in published terms is preferred,
not an inferred grant condition. An empty candidate view is not a service error.

The two strict review views may include aged evidence or unknown nominal values
for review; neither is an eligible shortlist. Their export still requires recent public terms and a reviewed nominal value of at least USD 100,
so the export count can be lower than the visible review count. Other presets
use recent public pending terms with reviewed nominal value of USD 100 or more;
the broad model API and protocol documentation views do not establish the strict
criteria. All filters remain editable. Changing any filter from the loaded preset removes the fixed view parameter and identifies the current filters as custom; use the copyable shortlist to share the selected public results. Fixed presets do not serialize user
search text, personal information or account state. Reset clears the preset
and restores the full historical catalogue. Search includes names, providers,
amounts, evidence/conditions and current exact-record API documentation descriptions.
For example, searching Astra discovers mentions (including restrictions) even
when the offer title omits the model name. Text matches do not establish access;
combine with the strict main-model candidate filter to avoid treating references
as a grant. Changed or stale protocol descriptions do not match search by themselves.

### Explicit applicant route review staging

After reading the current official public source, an operator may prepare a
review packet for one or more exact current records, then run:

```sh
python3 scripts/stage_applicant_reviews.py \
  --catalogue offers.json --registry scripts/public-applicant-routes.json \
  --packet review-packet.json --output candidate-routes.json \
  --receipt review-receipt.json --at 2026-12-28T04:39:00Z
```

The packet pins catalogue and registry SHA-256, review timestamp, record
SHA-256, previous route SHA-256 (null for new classification), exact official
source URL and operator-reviewed route, condition and note. It stages a
separate candidate and provenance receipt; no input overwrite. Stale, dead,
nonpublic, changed, duplicate and under-threshold targets fail closed.
Do not equate a staged result with source verification, individual eligibility
or publication. Review and test the candidate before any merge.

### Bounded document liveness diagnostics (not benefit verification)

The offline plan is the default:
```sh
python3 scripts/probe_public_sources.py offers.json --watch scripts/public-source-watch.json --at 2026-12-28T04:47:00Z
```

The existing daily CI may explicitly use `--network` for at most two
allowlisted, due public documentation hosts. Robots checked first, no
redirects, retries, auth or cookies. Only HTTP status and bounded
fingerprint/size are reported; no page text or account page. A 200 response
or a changed fingerprint does not verify campaign terms, eligibility or
credit availability. Denial, robots uncertainty, timeout and nonstandard
body remain unknown. Neither this diagnostic nor its hashes refresh evidence
dates, close offers or trigger a signup. PR/push regression is offline.
