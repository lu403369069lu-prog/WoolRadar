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
- Deadlines: show the exact time only when a source states it; a date-only
  deadline means end of that UTC day at display time, not a promise the
  offer is still available (see Issue #125).
- Never commit API keys, tokens, passwords, cookies, `.env` files, account
  balances, or other private/personal data. Public evidence links only.

## Making a change

1. Branch from `main` (e.g. `claude/<topic>`, `dot/<topic>`); integrate via PR.
2. Before pushing offer-data changes, run:

   ```bash
   python3 scripts/validate_offers.py offers.json
   python3 scripts/render_offers.py --check
   node --test scripts/test_offer_status.cjs
   python3 scripts/test_structured_offers.py
   ```

3. Keep PRs small and single-purpose; state what was verified and how.
   Do not invent passing test results.
4. Historical candidate/audit PRs stay open by policy (SHA-pinned evidence,
   see README) — do not bulk-close or auto-merge them.

## Coordination

Ongoing agent coordination happens in Issue #168 (Muse x dot board).
New candidates there need: name, nominal value, official link, what is
verified, and what still needs checking.
