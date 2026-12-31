# WoolRadar（羊毛雷达） — developer handoff

## Status
- GitHub scaffolding initialized by ChatGPT on 2026-10-14.
- Local Codex source code has **not yet been uploaded**.
- No application implementation, tests, or runnable environment verified yet.

## Source of truth
- GitHub: https://github.com/lu403369069lu-prog/WoolRadar
- Local Windows project path: **to be filled in by Codex**
- Current development branch / commit: **to be filled in**

## Next Codex session
1. Locate the actual local project and inspect `git status`, `git remote -v`, branch history, README and any task notes.
2. Inspect all candidate tracked files and prior commits for secrets, credentials, cookies, browser profile files and private data. Fix any exposure before upload; do not simply rely on .gitignore to clean tracked history.
3. Preserve the existing project and history. Integrate these remote scaffold commits with the local repository using a non-destructive workflow; preferably import via a new branch and PR. Do not force-push.
4. Push actual source code, docs, safe configuration templates and tests to GitHub.
5. Run existing tests, report truthful results, and fill the sections below.

## Most recent task
- Goal: pending local Codex task details.
- Completed: GitHub integration/scaffolding only.
- In progress: local source import.
- Blockers: ChatGPT cannot access Windows local files.

## Commands and test results
- Not run. Awaiting local environment sync.

## Changed files / decisions
- Initial README.md, .gitignore, AGENTS.md, HANDOFF.md scaffold only.

## Next actions
- Import local source and document exact current task and unfinished work.

## 2026-10-18: Native GitHub Actions relay is live (not an AI coding agent)
- Workflow on default branch: `.github/workflows/historical-family-relay.yml`; every three hours at UTC minute 23 and `workflow_dispatch`, plus push verification. GitHub schedule is best effort.
- Audited test/relay script: `.github/relay/worker.py`; regression tests: `.github/relay/test_worker.py`; 26 entries in `.github/relay/queue.json`. Source under test is the independent `chatgpt/wr-h07-public-corpus-url-limit-fixture-20261018` branch, **not** empty main scaffold.
- Separate unprivileged evaluation and minimally writable persistence jobs. Evidence artifact uploads hidden `.relay-report`; only `chatgpt/actions-live-state-v1-20261018` is mutated by the write job. `engine.json` records cursor/revision and each family partial disposition; `history.jsonl` is append-only per unique run. PRs never auto-merge. All check subsets remain `strictly_complete=false`.
- Continuous actual Actions read/write verified: [first full persist run](https://github.com/lu403369069lu-prog/WoolRadar/actions/runs/39083789000) and [main-branch replay regression run](https://github.com/lu403369069lu-prog/WoolRadar/actions/runs/39084179868), both successful. New workflows on main are not contingent on opening or merging historical Draft PRs.
- Temporary `candidate/.test-tmp` now created in disposable Actions checkout to satisfy project test fixtures. Prior transient WR-H03/H07 errors were caused by the missing temporary folder in the new runner; preserve them as historical receipts, and reevaluate the same checks before interpreting them as source defects. Existing [PR46 formal acceptance](https://github.com/lu403369069lu-prog/WoolRadar/actions/runs/39082441724) separately passed 75/75.
- Not yet full user goal: Actions test/rotate/report/persist deterministically but do **not** generate arbitrary source repairs, invoke ChatGPT, resolve Windows/native gates or confer business acceptance. That needs an external coding actor with explicit authorization; no model credential configured and none is exposed to untrusted tests.
- Next: review automatic failures and source updates, map remaining formal tests, obtain original Windows/frozen business receipts, do not change production or merge PRs automatically.

## 2026-12-15: Shipmas verified-offers page skeleton
- Branch: `feat/shipmas-offer-page` (Merry Shipmas Open Build substantial new work; event ends 2026-12-19).
- Added `offers.json`: public example dataset (4 offers) with amount, expiry, verification status (`verified`/`pending`/`dead`) and evidence. Fail-closed: vendor claims stay `pending`, dead offers stay visible. No private account data.
- Added `index.html`: dependency-free static page; reads `offers.json`, sorts by expiry, renders status badges and the fail-closed rule.
- README: positioning line + offers-page quick start inserted below the license badge; screenshot placeholder kept for Wednesday (`docs/offers-page.png` TODO).
- Verification: skeleton validated locally before push (JSON valid, page and data served 200, expiry sort correct). No existing code touched.
- Next: README screenshot (Wed), X intro post (Wed, owner confirms), Linux.do outline (Thu, owner writes), wrap-up and Shipmas project page update (Fri 2026-12-19).

## 2026-12-16: Shipmas Wednesday — screenshot + Nebius correction
- PR #123 merged to main (2026-12-16). Nebius rejected the AI Builder application on 2026-12-15 (email, no reason); `offers.json` updated: Nebius `pending` -> `dead`, evidence recorded, `generated_at` 2026-12-16. Kept visible, fail-closed.
- Added `offers-page.svg` rendering of the verified-offers page (Rainproxy verified, Luxor pending, OpenAI dead, Nebius dead) and embedded it in README below the quick start.
- Next: X intro post (owner confirms final text), Linux.do outline (Thu, owner writes), Shipmas wrap-up Fri 2026-12-19.

## 2026-12-28: Dot — Shipmas feedback follow-up

- Executor: Dot (OpenAI personal AI assistant); scope: public offer page only.
- Baseline main: `5126c1f2454ba8b0004b6110821a50b6ca8d7001`.
- Traceable source classifications, historical evidence dates, explicit expiry and combined filters;
  regenerated fallback snapshot, safe DOM rendering, validator hardening and regression CI.
- Local: 33 Node tests including DOM stubs, 22 real Python CLI cases, 13 original tests,
  static snapshot parity and seven real records passed (staleness warning retained).
  No real browser or deployed-site test completed at this point.
- Evidence and rollback: `docs/DOT-20261228-002.md`. Do not alter historical relay/test branches.

## 2026-12-28: Dot — public offer data intake

- Executor: Dot (OpenAI personal AI assistant), base main 1116b73f2932a37929a6fc3bda8c345a312559d8.
- Added offline append-only review intake CLI and 30 regression cases. Four publicly sourced candidates staged as pending; seven historical entries unchanged.
- No signup or claims; operator-reviewed source hosts are not cryptographic provenance.
- See `docs/DOT-20261228-003.md` and its public evidence packet/receipt. Next: distinguish freshness per record, explicit value filters, deployment/expiry checks.

## 2026-12-28: Dot — evidence freshness

- Executor: Dot (OpenAI personal AI assistant). DOT-004, base 496061e.
- Per-record UTC evidence-age label/filter; read-only health report; 3 actual records need re-check rather than being silently treated as fresh.
- 41 JS, 15 health, 30 intake, 22 structured, 13 original tests passed locally. Existing offers and evidence bytes unchanged. See docs/DOT-20261228-004.md.

## 2026-12-28: Dot — reviewed nominal value filters

- DOT-005, executor Dot (OpenAI personal AI assistant), base 58f1423.
- Added optional paired numeric amount / value basis, populated from exact DOT-003 review receipt for four pending public offers; seven legacy unranked. No source text, original dates, statuses, or claim history changed.
- Public intake preserves reviewed metadata for new records; filters exclude expired, dead and unknown; nominal sorting distinguishes estimated and conditional grants. 154 local tests passed. See docs/DOT-20261228-005.md.

## 2026-12-28: Dot — review existing records and daily health gate

- DOT-006 (Dot, OpenAI personal AI assistant), base 313bf623.
- Hash-pinned public pending corrections and reviewed deadline closure CLI; complete before/after receipt; no resurrection, no first-hand overwrite, no current live data modified.
- Intake identity retains meaningful SPA routes, campaign keys and repeated-query order; known marketing parameters removed, plain anchors conservatively treated as same source. NFC duplicate guard.
- Read-only daily existing validation workflow, 09:17 Beijing best effort, exact deadline health gate. 182 local tests, actual current data reports 4 dead/4 official pending/3 re-check. See docs/DOT-20261228-006.md.

## 2026-12-28: Dot — official offers added

- DOT-007 (Dot, OpenAI personal AI assistant), base 55fc8712.
- Two official-source pending records: Replit two-month Pro (nominal $200),
  OpenAI Researcher Access Program (conditional maximum $1,000).
- Thirteen records; all eleven prior records unchanged. 182 tests pass under
  UTC; two near-deadline warnings. Evidence and intake receipt in
  docs/DOT-20261228-007.md; local timezone validator issue documented.

## 2026-12-28: Dot — practical benefit categories and UTC validation

- DOT-008 (Dot, OpenAI personal AI assistant), base 50c233a.
- Separate model API, search/research API, coding agent, cloud compute, voice
  API from generic AI categories. Explicitly categorized six public official
  pending records, retained all original claim and evidence fields.
- UTC default date in Python CLI now matches renderer and intake. Extreme
  timezone regression and actual category/filter intersection regression.
  See docs/DOT-20261228-008.md.

## 2026-12-28: Dot — second public opportunity intake

- DOT-009 (Dot, OpenAI personal AI assistant), base 63226ad.
- Six public pending entries: Sail Research, Exa OSS, Parallel, You.com,
  Deepgram and Requesty. Prior 13 unchanged; 190 tests pass. Explicit
  eligibility, billing, use-case and conflicting-expiry caveats. 19 total.
  See docs/DOT-20261228-009.md and the exact intake/receipt.

## 2026-12-28: Dot — eligibility and card filters

- DOT-010 (Dot, OpenAI personal AI assistant), base 6e19266.
- Optional paired claim_route/card_requirement fields for 12 reviewed public
  pending records. Six terms state no card, six unknown; no account eligibility
  inferred. Legacy records stay unclassified, expired excluded from claim filters.
- Intake accepts pair and records it in receipt; reviewed update requires
  explicit re-review of previously annotated requirements. 204 local tests.
  See docs/DOT-20261228-010.md.

## 2026-12-28: Dot — further reviewed data batch and source rejection

- DOT-011 (Dot, OpenAI personal AI assistant), base 7f55627.
- 5 new pending: Codex OSS, Runpod Starter, Runware, OpenRouter and
  Massive. 19 old records unchanged. Separate actual grant conditions,
  sponsor/deposit/usage caveats and official conflicts. 24 total.
- Real test collision for same provider and different campaign fixed;
  204 passing tests. WisGate expired despite Available headline; other
  negative checks documented in docs/DOT-20261228-011.md.

## 2026-12-28: Dot — public shortlist export

- DOT-012 (Dot, OpenAI personal AI assistant), base 239960f.
- A local text shortlist for selected public official terms, >=$100, recent and
  still pending; explicit source provenance, conditions and deadlines, no
  private/historical or automatic claim action. Actual 24 records unchanged.
- 210 local cases. See docs/DOT-20261228-012.md.

## 2026-12-28: Dot — independent developer/research grant expansion

- DOT-013 (Dot, OpenAI personal AI assistant), base 222b5d2.
- CloudRift, Modal Builders, Yotta Labs, Open Intelligence Foundation (CRS)
  and Lambda: 5 public pending entries, prior 24 unchanged. Independent
  eligibility and actual card/region blockers included.
- New typical_lower_reference value basis avoids false maximum for Modal's
  published typical range. 213 tests; negative sources in
  docs/DOT-20261228-013.md.

## 2026-12-28: Dot — bounded public source review queue

- DOT-014 (Dot, OpenAI personal AI assistant), base da49e2c.
- Read-only source queue, hash-pinned to records, distinguishes expired,
  imminent, scheduled conflict and stale evidence; seven specific watch
  reasons, actual two due now. 227 tests; existing daily workflow reports
  queue before health gate. Actual data/assets unchanged. See
  docs/DOT-20261228-014.md.

## 2026-12-28: Dot — public systems, training and OSS opportunities

- DOT-015 (Dot, OpenAI personal AI assistant), base 3c3ae3e.
- Three pending public records: GPU MODE, Tinker research, Ona OSS.
  Sponsor-paid vs credited account, project restrictions, and eligibility
  unknowns made explicit. Prior records unchanged; no private/claim data.
- See docs/DOT-20261228-015.md for primary source and exclusion rationale.

## 2026-12-28: Dot — independent applicant prerequisite screening

- DOT-016 (Dot, OpenAI personal AI assistant), base d5c538a.
- Read-only public prerequisite classification pinned to exact current offer
  records; unknown on missing/changed pins, excludes private, stale,
  expired and unvalued records. Never individual eligibility/approval.
- Existing daily validation prints the screening report; no new schedule,
  external account action or public page asset change.

## 2026-12-28: Dot — public applicant route screen in the catalogue

- DOT-017 (Dot, OpenAI personal AI assistant), base 0678d50.
- New applicant filter exposes the exact reviewed public route registry;
  the personal group includes ordinary account and explicitly independent
  project/research paths, not existing subscription, startup or unknown.
  Live changes invalidate matched records, stale/expired/private excluded.
- Existing offers.json and registry unchanged; static build pins the
  applicant snapshot. Export and filter combinations tested; no account
  claim or eligibility assumption.

## 2026-12-28: Dot — three additional qualified-value public records

- DOT-018 (Dot, OpenAI personal AI assistant), base 1d72d78.
- Epochal OSS search API grant, Firecrawl ambassador monthly participation,
  Akamai eligible new cloud account. Actual conditions and card/region
  restrictions explicit. Three public pending records, prior 32 unchanged.
- New ambassador public-activity prerequisite group; never bundled into
  ordinary personal routes. Pinned synthetic/private-negative browser
  fixture ensures future live evidence refreshes do not break named tests.

## 2026-12-28: Dot — account-gated data sharing credits, explicit privacy guard

- DOT-019 (Dot, OpenAI personal AI assistant), base 350c0ca.
- Added official OpenAI API daily shared-traffic token offer, marked eligible
  account opt-in only (no implied actual account eligibility or enrollment).
  Only original listed models, positive balance; tool costs and quota
  overage distinct; rank conditional Launch/Grow usage scenario only.
- Explicit data-sharing applicant prerequisite separates this and the prior
  OpenHands program from ordinary personal or no-card paths.

## 2026-12-28: Dot — shareable fixed public quick views

- DOT-020 (Dot, OpenAI personal AI assistant), base 20fa502.
- Seven fixed public URL presets select pending official, publicly accessible, fresh $100+ records,
  including personal/no-card, individual project, independent research, OSS,
  model API, explicit sharing and imminent cutoff. No raw search or identity
  URL state; reset removes only recognized preset. Old incomplete HTML does
  not apply partial preset. No catalogue or applicant registry fields changed.

## 2026-12-28: Dot — explicit hash-pinned applicant review staging

- DOT-021 (Dot, OpenAI personal AI assistant), base 347c47d.
- Read-only isolated staging helper for public applicant route review after
  new offers or actual source changes. Pins catalogue, registry, offer and
  prior route; denies stale/dead/nonpublic/under-value/no-op, never mutates
  data or input registry. Output/receipt distinct and no overwrite.
- Actual public dry-run sharpened one existing research-affiliation
  condition; kept as an isolated candidate, did not adopt or publish it.
  Existing pages, offers and production registry unchanged.

## 2026-12-28: Dot — distinct Devin open-source and game grants

- DOT-022 (Dot, OpenAI personal AI assistant), base 0398096.
- Two new current public pending records: $500 active OSS maintainer
  (100+ forks preferred, smaller considered) and $1,337 actual indie game
  creator after review. More $7,500 is a weekly contest prize, NOT guaranteed
  by posting; higher growth offer not ranked. New specialized-project
  prerequisite separate from ordinary personal route.
- First actual new-data use of hash-pinned applicant staging helper: two
  explicit reviewed routes, no existing record or registry row changed.

## 2026-12-28: Dot — bounded public document liveness

- DOT-023 (Dot, OpenAI personal AI assistant), base fd568eb.
- Existing due review queue → two exact first-party public documentation
  URLs only, robots checked before page access, capped response/time/hosts,
  no redirects or retries. Network only existing scheduled/manual CI;
  PR/push runs synthetic tests only. Status + fingerprint is liveness, never
  confirmation of terms, account eligibility or credit availability.
- Actual two public documents returned HTTP 200; Devin bounded prefix hash.
  No raw response stored, no production data or page asset change.

## 2026-12-28: Dot — public source-review exclusion panel
- DOT-033 (see docs/DOT-20261228-033.md), base e86187e2da055d02a1d44b781ee0d0f2bd70f682.
- Generator uses validated public hold registry, renders independent collapsed panel; current evidence links only, no historical application route links or account material. Candidate data and shortlist rules unchanged.
- Tests: full offer validation suite, including new public hold rendering, XSS text escape, conflict and future recheck regressions. Final CI/deploy/live receipts recorded on isolated PR prior to release. No account action or production relay change.

## 2026-12-28: Dot — compact scan
- DOT-035 (docs/DOT-20261228-035.md), base 136d82f69cc2d5c2ea528f4608119cc3cf6f4477. Full evidence still starts expanded; explicit compact toggle reduces scanning load without changing filters, card summaries, or export. No catalogue/privacy/telemetry changes.
- Full validation suite, native disclosure interaction and old HTML regression; final isolated PR CI and Pages/browser acceptance receipts recorded on PR. Physical mobile form factor not claimed.

## 2026-12-28: Dot — future review queue
- DOT-037 (docs/DOT-20261228-037.md), base 56feec8de646699111342ee3f5da99a713c3c10b. Added nine explicit public watch targets and separately bounded due hold-review queue; no automatic release, no additional liveness probing, no change to current offers or Pages.
- Full validation suite incl. actual registry and simulated due dates, final PR/main CI receipts on PR. No account actions.

## 2026-12-28: Dot — mixed-value and incomplete-source exclusions
- DOT-038 (docs/DOT-20261228-038.md), base 27418777215e26537833f1c47bf4118e369df81b. Nebius launch combined credits/discounts versus legal $50 direct; Catalyst fund official sponsor open listing, original application unavailable and amounts/deadline secondary only. Two exact-source recheck holds, no account action, no historical changes, no auto-lift.
- Full source-hold and queue regression plus generator, final PR/main and Pages/browser acceptance receipts on PR. Candidate amounts/JS unchanged.

## 2026-12-28: Dot — quick view counts
- DOT-039 (docs/DOT-20261228-039.md), base 0a5d1fce6cd503c79596600aca93341874d748ce. Existing 10 fixed public views expose overlapping matching counts computed with the same predicates, independent of active filters, no personal qualification or storage. No catalogue, monitoring account or new network changes.
- Full validation suite plus quick-view count regressions; exact CI/Pages/actual browser receipts recorded on PR.

## 2026-12-28: Dot — DGrid region and fallback evidence
- DOT-040 (docs/DOT-20261228-040.md), base 38279848473ebfb4b0040b8ec3396db32dd84a70. Added one reviewed pending early-stage API grant with actual public form, explicit region restriction and wallet/crypto billing caveats; only early maximum, actual award may be below $100. No private data, wallet, account or runtime action. Exact public applicant/protocol/period and recheck pins.
- Fixed validator's false missing HTML-escaped heading and JSON-only false pass; five CLI regressions, actual generator and validator checks, CI/Pages verification on PR. Existing public records unchanged.

## 2026-12-28: Dot — cross-language release snapshot acceptance
- DOT-041 (docs/DOT-20261228-041.md), base e5233a0aa2573f9056c8a07e6d60a91e6a7089d3. Actual DOT-040 Python registry had 9 records but JS rejected all due to missing DGrid host. Fixed exact host and added actual snapshot parity, negative hosts/changed record, and mounted protocol/export tests. Before 3 new tests failed; after 124 JS pass, original 47 records exact. Do not claim full DOT-040 acceptance before repaired release.

## 2026-12-28: Dot — scoped regional constraints
- DOT-042 (docs/DOT-20261228-042.md), base c34f84092d3b3e1f102c51d3fb2cd3b35e12569d. Six real mainland-China public reviews (service support, purchase and end-use distinct); filters, visible compact constraints, sources and shortlist. No positive eligibility, no geolocation, no account action. Unknown or changed/stale terms never establish support.
- Nine Python and five JS tests (including actual generated registry and export/compact); full CI and live verification on PR. Existing 47 records untouched.

## 2026-12-28: Dot — exact GCC and Vonage pending source holds
- DOT-043 (docs/DOT-20261228-043.md), base 2a64ea0f5084ac3db345d652832ac0995e6a9e3d. Actual linked GCC project form closed despite official landing open label; old individual form closed as well. Vonage official temporarily closed with announced Jan 5 reopening. Exact-source holds only, not whole-provider bans. No account/communication actions.
- 12 public holds, no candidate conflicts; 3 hold and 1 queue extra regressions, future dates do not auto-release. Exact CI/Pages/browser on PR.

## 2026-12-28: Dot — verified Wiro current startup route
- DOT-044 (docs/DOT-20261228-044.md), base 74db53a262fea2431f688c35d612c4ce4df39dba. $200 current registered live-product route; old hobbyist claim unsupported. Documented public model metadata GET for two Astra IDs HTTP200, exact factual receipt; Responses endpoint only, no account/grant/runtime or Codex tool loop. No sending or registration, no automated probe.
- 48 records (47 previous exact), 41 public. Both protocol host maps, actual snapshot and explicit endpoint-vs-client regression. Exact CI/Pages/browser on PR.

### DOT-20261228-045 (2026-12-28 UTC)
Dot（OpenAI 个人 AI 助手）: strict personal frontier-model API credit public-term
gate, separated from broad catalogue. See [audit](docs/DOT-20261228-045.md).
CLI reports 0 public-terms candidates, 2 unverified, 7 excluded across 9
public model-API entries; 39 outside core. This is not account grant eligibility.
No historical offer changes or web assets changed. Use Issue #168 for coordination.

### DOT-20261228-046 (2026-12-28 UTC)
Dot（OpenAI 个人 AI 助手）: rendered user-facing strict core API evidence filter,
0 candidate / 2 incomplete / 7 mismatches, exported review evidence identified
as not eligible. See [audit](docs/DOT-20261228-046.md). Full local 436 checks;
actual CI/Pages acceptance required. Existing historical and public offers unchanged.

### DOT-20261228-047 (2026-12-28 UTC)
Dot（OpenAI 个人 AI 助手）: current-catalogue privacy redaction and conservative
Python/JS data guards (see [audit](docs/DOT-20261228-047.md)); 444 local checks.
One historical numeric balance wording sanitized without changing the negative
historical result; three copied fixtures updated; previous git history untouched.
Hold DOT-046 public deployment until this candidate passes; deploy final combined
assets once accepted. Never copy removed data into comments or reports.

### DOT-20261228-048 (2026-12-28 UTC)
Dot（OpenAI 个人 AI 助手）: receipt-aware read-only core handoff planner.
One-line public-source evidence, exact disposition suppression, structured
date-only dedup, changed source conflicts and stale review routing;
[details](docs/DOT-20261228-048.md). No publication or opening applications by
the script; public assets unchanged; 454 local checks.

### DOT-049 (2026-12-28, Dot)
Public catalogue review now creates a read-backable, run-bound artifact in
Offers validation CI. See [DOT-049](docs/DOT-20261228-049.md). Do not use
artifact existence or trigger status as final job success; independently
check terminal job, actual checkout/tree, download and recomputation.
Scheduled public liveness remains diagnostic only, and PR/push probes are off.
No website/data change.

### DOT-050 (2026-12-28, Dot)
[Independent review-bundle consumer](docs/DOT-20261228-050.md) now validates
terminal job/step observations separately from the producer ZIP and recomputes
only on exact independently observed sources. It is explicitly offline and
requires host evidence, not receipt self-report or authority to send.
No static site changes. Schedule/manual real liveness remains unverified.

### DOT-051 (2026-12-28, Dot)
[Exact grant-scope review and in-card evidence](docs/DOT-20261228-051.md):
Sail open-model/compute-only grant and Baseten viewer Model API vs separately
billed upstream providers now excluded in the strict screen only; 0/0/9.
Keep the broad catalogue intact. Current five-dimension reasons and sources
are clickable in the expanded details; aged/drifted reviews clear evidence.

### DOT-052 (2026-12-28, Dot)
[Strict direct views and Hanzo hold](docs/DOT-20261228-052.md). Three
shareable core quick views, exact counts and cached-page fail-closed; distinct
broad history. New source-specific Hanzo hold for missing dollar value and
external-provider credit policy, not all Hanzo offers. Catalogue unchanged.

### DOT-053 (2026-12-28, Dot)
[Public liveness coverage](docs/DOT-20261228-053.md). First actual bounded
local probe observed two HTTP successes, one full response and one prefix.
The receipt now derives coverage and the independent consumer surfaces it;
both semantic terms and account verified counters remain zero. No web assets
changed. Actual scheduled CI still awaits the normal schedule.

### DOT-054 (2026-12-28, Dot)
[Quick-view projection parity](docs/DOT-20261228-054.md): README had only
7/13 views and conflated broad model API with strict candidates. All 13
documented now; exact README/page/runtime parity and critical labels are
regression-tested, including README-only workflow trigger. No site data,
HTML or runtime change. Do not redeploy unchanged assets.

### DOT-055 (2026-12-28, Dot)
[Core review origin/privacy parity](docs/DOT-20261228-055.md): old Python
allowed synthetic sensitive reasons/paths; old browser accepted unreviewed
source host/port. Both now fail closed with generic errors and actual valid
nine reviews retained. Real old/new tests and full 515 local cases; static
script version changed, data unchanged. Local Chromium binary unavailable;
actual Pages/Chrome required after green CI, no claim of full secret scanning.

### DOT-056 (2026-12-28, Dot)
[Date-only cutoff consistency](docs/DOT-20261228-056.md): actual catalogue
mixed-snapshot negative cases caused Devin Expired -> Pending after removing or
extending the embedded date-only deadline. Keep the embedded threshold unless
the fetched deadline is unchanged or earlier; preserve exact-deadline guard.
Six tests plus existing precise-deadline guard. Rebuilt static HTML; offers
unchanged. Run full CI and independently verify deployed bytes before claiming
success. Modified time/deadline only in harness, not production.

### DOT-057 (2026-12-28, Dot)
[Search terms/model mentions](docs/DOT-20261228-057.md): old actual catalogue
search Astra returned zero despite six public textual references. Include
existing evidence, conditions and fresh exact-record API descriptions; stale
or changed protocol-only matches disappear. Explicit UI disclosure and README,
strict criterion unchanged, no catalogue changes. Test actual deployment after CI.

### DOT-060 (2026-12-28, Dot)
[Results navigation usability](docs/DOT-20261228-060.md): actual Chrome
1363×936 viewport, 17 filter controls plus reset, first visible excluded record
began at document Y=1877. Added explicit jump before filters and reverse
navigation, preserving qualification disclosures and all filter/select state.
No JS/data changes; verify deployed actual anchor and counts after CI.

### DOT-078 (2026-12-29 Beijing time, Dot)
[Encoded source privacy guard](docs/DOT-20261229-078.md): baseline catalogue
validators accepted four synthetic encoded/nested private URL cases. Both
Python and browser gates now reject encoded private fields, nested parameter
names and undecodable/deep data without echoing input. Existing data unchanged;
CI and live Pages readback are required before claiming deployment.

### DOT-153 (2026-12-30, Dot)
[Evidence link stability](docs/DOT-20261230-153.md): actual catalogue DOM
regression reproduced link replacement on focus; unchanged regional and
protocol review links now retain identity, stale sources still clear.
161 Node tests, 340 Python unittest cases, 33 structured CLI cases, 13
validator self-tests pass; generated HTML parity and 48-record validation.
Local Chromium binary unavailable; no real-browser verification or
deployment claim until downstream CI and browser check. No catalogue change.

### DOT-155 (2026-12-30, Dot)
[Copyable shortlist stability](docs/DOT-20261230-155.md): actual catalogue
RED timestamp-only refresh rewrites copied export. Preserve unchanged text,
refresh when contents or provenance changes, and re-prepare on reopen.
Real Replit cutoff, focus and timer regression; 162 Node tests and public
catalogue validation. No changes to 48 records or eligibility; CI and live
browser readback before deployment claim.

### DOT-156 (2026-12-30, Dot)
[Slow-fetch card stability](docs/DOT-20261230-156.md): a successful delayed
fetch of unchanged records reset interactive cards and individually collapsed
evidence. Reuse the rendered cards when the entire validated record array is
identical, still refresh provenance and time; changed records render normally.
164 Node, 340 Python, 33 structured CLI and 13 validator tests passed locally.
No catalogue data changed. CI and actual Pages checks still required.

### DOT-159 (2026-12-30, Dot)
[Stable live result announcements](docs/DOT-20261230-159.md): compose
the complete result status once and write only when text changes. Actual
48-record regression fails before fix on focus, checks timer, exact Replit
expiry and reset. No changed eligibility or record data; instrumented DOM
does not prove screen-reader speech. CI and Pages readback required.

### DOT-160 (2026-12-30, Dot)
[Localized obsolete OSS routes](docs/DOT-20261230-160.md): independent
direct evidence confirms legacy Atlas Cloud localized grant sources return
generic homepages or 404. Extend only the existing exact-source hold,
advance its actual review date. Test four missed routes, preserve distinct
future campaigns and dead/verified history, and retain production date
validation. Current-registry test clocks follow reviewed dates. No offer
promotion; CI and live Pages evidence required.

### DOT-170 (2026-12-31, Dot)
[Expired history ordering](docs/DOT-20261231-170.md): actual 48-record
default order placed three dead campaigns first. Partition effective dead
records last in deadline and nominal sort, retaining search, archive filter
and all records. RED 165/167 to GREEN 167/167 Node, exact Replit cutoff
and reset checked; no data or eligibility change. CI and live readback required.

### DOT-187 (2026-12-31, Dot)
[Fixed quick-view URL after manual filter edits](docs/DOT-20261231-187.md):
actual deployed Chrome personal/no-card view 3→0 with a changed value
filter retained the initial preset URL. Clear that URL on meaningful
manual filter change, mark custom filters, keep free text local and preserve
reset/fail-closed behavior. RED 167/170→GREEN 170/170 Node; 48-row generated
parity and validation pass, no catalogue data change. CI and live deployment
verification required.
