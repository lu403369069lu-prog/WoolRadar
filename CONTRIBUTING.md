# Contributing to WoolRadar

> Maintained by li, with help from two personal AI agents: **Dot** (code and
> opportunity discovery) and **Muse** (li's personal agent — eligibility
> checks, applications and repository upkeep). Agent-authored changes say so
> in the commit message / PR body.

## Ground rules (fail-closed)

- An offer is only marked `verified` with first-hand evidence. Vendor claims
  stay `pending`; dead offers stay visible as `dead` — never delete history.
- Every offer record carries the six structured metadata fields
  (`source_type`, `source_access`, `evidence_date`, `category`,
  `deadline_at`, `deadline_source`). Unknown dates are `null`, never guessed.
- Deadlines: `expires_at` is the date-only expiry (YYYY-MM-DD or null);
  an exact `deadline_at` must fall on that same UTC date and be paired
  with `deadline_source`. Show the exact time only when a source states
  it; a date-only deadline means end of that UTC day at display time, not
  a promise the offer is still available (see Issue #125).
- Never commit API keys, tokens, passwords, cookies, `.env` files, account
  balances, or other private/personal data. Public evidence links only.

## Strict screening (core offers)

A candidate only counts as a core offer when **all five** hold, each backed
by an official link and a verification date:

1. An individual can apply — no company required.
2. No passport / government-ID requirement the maintainer cannot meet.
3. Mainland-China accounts are supported (region list checked, not assumed).
4. The credit buys a genuine first-party model API (OpenAI / Anthropic /
   Google), not product-internal points or a third-party wrapper.
5. Nominal value is at least USD 100 of general-purpose API credit.

Record the verification date, the exact deadline (with source), and the
card condition (required / not required / conditional / unconfirmed) for
every candidate. Anything failing a criterion stays listed as excluded or
pending with the reason — never silently dropped, never rounded up.

## Making a change

1. Branch from `main` (e.g. `claude/<topic>`, `dot/<topic>`); integrate via PR.
2. After changing offer data, regenerate the rendered artifacts first, then
   validate (running `--check` before regenerating fails on stale output):

   ```bash
   python3 scripts/render_offers.py
   python3 scripts/validate_offers.py offers.json
   python3 scripts/render_offers.py --check
   node --test scripts/test_offer_status.cjs
   python3 scripts/test_structured_offers.py
   ```

3. Keep PRs small and single-purpose; state what was verified and how.
   Do not invent passing test results. "No CI run" is not "CI green":
   check the workflow path filters actually cover your files.
4. Merge only after the PR's applicable CI checks are all green. If no
   check ran because of path filters, say so in the PR and arrange an
   applicable check before merging. A local run is not a substitute
   for green CI.
5. Historical candidate/audit PRs stay open by policy (SHA-pinned evidence,
   see README) — do not bulk-close or auto-merge them.

## Coordination

Ongoing agent coordination happens in Issue #168 (Muse x dot board).
New candidates there need: name, nominal value, official link, what is
verified, and what still needs checking.
