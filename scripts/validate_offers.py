#!/usr/bin/env python3
"""Validate WoolRadar offers.json (schema v1). Stdlib only, no network.

Fail-closed structural checks for the live offers page (index.html fetches
offers.json and injects fields via innerHTML). Errors fail CI; warnings
(staleness, index.html static-fallback drift, soon-to-expire) are printed
but pass unless --strict-warnings is given.

Usage:
    python scripts/validate_offers.py [offers.json] [--index index.html]
    python scripts/validate_offers.py --self-test
    python scripts/validate_offers.py offers.json --today 2026-12-27

Exit codes: 0 = pass, 1 = validation errors, 2 = usage / I/O error.
Link checking is format-only on purpose: fetching evidence_url in CI would
be flaky (login walls, bot blocks) and is not needed to catch typos.
"""

from __future__ import annotations

import argparse
import copy
import html
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse,parse_qsl,unquote


def unique_object(pairs):
    """Reject ambiguous JSON object keys, including escaped equivalents."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"non-JSON numeric constant: {value}")

SCHEMA_VERSION = 1
STATUSES = ("verified", "pending", "dead")
TOP_FIELDS = {"schema_version", "generated_at", "fail_closed_rule",
              "status_legend", "offers"}
OFFER_FIELDS = {"name", "provider", "amount", "status", "expires_at",
                "evidence", "evidence_url", "notes"}
META_FIELDS = {"source_type", "source_access", "evidence_date", "category", "deadline_at", "deadline_source"}
VALUE_FIELDS = {"value_usd", "value_basis"}
CLAIM_FIELDS = {"claim_route", "card_requirement"}
CLAIM_ROUTES = ("signup", "account_verification", "business_email", "existing_subscription", "eligible_account_opt_in", "reviewed_project", "reviewed_application", "reviewed_startup", "reviewed_research", "backed_startup")
CARD_REQUIREMENTS = ("not_required", "required", "conditional", "unknown")
VALUE_BASIS = ("direct_credit", "price_equivalent", "reviewed_credit", "reviewed_maximum", "subscription_value", "typical_lower_reference")
SOURCE_TYPES = ("first_hand", "account_decision", "official_terms", "unverified")
SOURCE_ACCESS = ("private_record", "login_required", "public_source", "unknown")
CATEGORIES = ("ai-credits", "model-api", "search-api", "coding-agent", "compute", "voice-api", "residential-ip", "games", "community", "other")
TEXT_FIELDS = ("name", "provider", "amount", "evidence", "notes")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_IN_TEXT_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def parse_date(value):
    """Return a date for a strict YYYY-MM-DD string, else None."""
    if not isinstance(value, str) or not DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def check_url(url):
    """Return an error string if url is not a clean https URL, else None."""
    if not isinstance(url, str) or not url or url != url.strip():
        return "evidence_url must be a non-empty string without surrounding whitespace"
    if any(c in url for c in ' \t\r\n<>"\''):
        return f"evidence_url contains forbidden characters: {url!r}"
    if "\\" in url or any(ord(c) < 33 or 127 <= ord(c) <= 159 for c in url):
        return "evidence_url contains a backslash or control character"
    try:
        parts = urlparse(url)
    except ValueError:
        return "evidence_url is malformed"
    if parts.scheme != "https":
        return f"evidence_url must use https: {url!r}"
    if not parts.netloc or "." not in (parts.hostname or ""):
        return f"evidence_url host looks invalid: {url!r}"
    if parts.username or parts.password:
        return f"evidence_url must not embed credentials: {url!r}"
    try:
        _ = parts.port
    except ValueError:
        return f"evidence_url port is invalid: {url!r}"
    return None


# Conservative public-catalogue guard. It is not a general secret scanner.
# Report only the field/class, never matched data or the offending record name.
_PRIVACY_PATTERNS=(
 ("email",re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I)),
 ("credential-like",re.compile(r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
 ("labelled credential or invitation",re.compile(r"(?:api[ _-]?key|secret[ _-]?key|access token|invite code|invitation code|redemption code|密钥|邀请码|兑换码)\s*[:=：]\s*[A-Za-z0-9_-]{8,}",re.I)),
 ("observed account balance",re.compile(r"(?:account balance\s*(?:still\s+)?(?:showed|was|is|[:=])\s*|(?:账户|账号|我的)余额\s*(?:显示|为|是|[:：=])?\s*)(?:USD\s*|[$¥￥])?\s*\d+(?:[.,]\d+)?",re.I)),
)
_PRIVATE_QUERY_KEYS={"key","apikey","secret","token","accesstoken","refreshtoken","code","invite","invitecode","invitation","invitationcode","redeem","redemptioncode","email","account","accountid","userid","password","referralcode","ref"}
def privacy_issue(field,value):
    if not isinstance(value,str):return None
    for kind,pattern in _PRIVACY_PATTERNS:
        if pattern.search(value):return kind
    if field in ("evidence_url","deadline_source"):
        try:
            u=urlparse(value)
            if u.username or u.password:return "URL credentials"
            for k,v in parse_qsl(u.query,keep_blank_values=True):
                if re.sub(r"[^a-z0-9]","",k.casefold()) in _PRIVATE_QUERY_KEYS:return "private URL parameter"
            # Decode URL data conservatively, including nested return URLs and
            # hash-router parameters. Never print decoded values in errors.
            decoded=value
            for _ in range(4):
                if any(pattern.search(decoded) for _,pattern in _PRIVACY_PATTERNS):
                    return "private encoded URL data"
                for k in re.findall(r"[?&#;]([^?&#;=]+)=",decoded):
                    if re.sub(r"[^a-z0-9]","",k.casefold()) in _PRIVATE_QUERY_KEYS:
                        return "private URL parameter or fragment"
                if not re.search(r"%[0-9a-fA-F]{2}",decoded):break
                try:next_value=unquote(decoded,errors="strict")
                except UnicodeError:return "undecodable URL data"
                if next_value==decoded:break
                decoded=next_value
            else:return "deeply encoded URL data"
            if re.search(r"(?i)(?:token|key|invite|code|email|password)=",u.fragment):return "private URL fragment"
        except ValueError:pass # format validation later
    return None

def guard_public_auxiliary(row):
    """Apply the catalogue privacy boundary to public sidecar/receipt metadata.

    Call before rendering, staging or even dropping a stale pin. Validate
    the row's schema separately; this is a bounded pattern guard, not DLP.
    Never include the matched text, field value, or record identity in errors.
    """
    url_fields={"source_url","current_evidence_url","candidate_sources",
                "new_source","deadline_source","source","upstream_source"}
    for field, value in row.items():
        values=value if isinstance(value,list) else [value]
        for v in values:
            if not isinstance(v,str):
                continue
            kind=privacy_issue("evidence_url" if field in url_fields else field,v)
            if kind or any(privacy_issue("evidence_url",url)
                           for url in re.findall(r"https?://[^\s<>\"']+",v,re.I)):
                raise ValueError("public auxiliary privacy guard")

def validate(data, today, max_stale_days=7, report_expired=False):
    """Return (errors, warnings) lists of strings for parsed offers data."""
    errors, warnings = [], []

    if not isinstance(data, dict):
        return ["top level must be a JSON object"], warnings
    if any(privacy_issue("field",k) or privacy_issue(k,v) for k,v in data.items() if isinstance(k,str)) or (isinstance(data.get("status_legend"),dict) and any(privacy_issue("field",k) or privacy_issue(k,v) for k,v in data["status_legend"].items() if isinstance(k,str))):
        return ["top level: public privacy guard"],warnings
    missing = TOP_FIELDS - data.keys()
    unknown = data.keys() - TOP_FIELDS
    if missing:
        errors.append(f"top level missing fields: {sorted(missing)}")
    if unknown:
        errors.append(f"top level unknown fields (schema v{SCHEMA_VERSION}): {sorted(unknown)}")

    version = data.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}, got {version!r}")

    generated = parse_date(data.get("generated_at"))
    if generated is None:
        errors.append(f"generated_at must be YYYY-MM-DD, got {data.get('generated_at')!r}")
    elif generated > today:
        errors.append(f"generated_at {generated} is in the future (today {today})")
    elif (today - generated).days > max_stale_days:
        warnings.append(
            f"generated_at {generated} is {(today - generated).days} days old "
            f"(> {max_stale_days}); offers data may be stale")

    rule = data.get("fail_closed_rule")
    if not isinstance(rule, str) or not rule.strip():
        errors.append("fail_closed_rule must be a non-empty string")

    legend = data.get("status_legend")
    if not isinstance(legend, dict) or set(legend) != set(STATUSES):
        errors.append(f"status_legend keys must be exactly {sorted(STATUSES)}")
    elif any(not isinstance(v, str) or not v.strip() for v in legend.values()):
        errors.append("status_legend values must be non-empty strings")

    offers = data.get("offers")
    if not isinstance(offers, list) or not offers:
        errors.append("offers must be a non-empty list")
        return errors, warnings
    if len(offers) > 500:
        errors.append(f"offers has {len(offers)} entries; sanity cap is 500")

    seen_keys, seen_urls = {}, {}
    for i, offer in enumerate(offers):
        where = f"offers[{i}]"
        if not isinstance(offer, dict):
            errors.append(f"{where} must be an object")
            continue
        hits=[(field,privacy_issue("field",field) or privacy_issue(field,value)) for field,value in offer.items() if isinstance(field,str)]
        hits=[(field,kind) for field,kind in hits if kind]
        if hits:
            # Avoid leaking the record or sensitive field names in CI.
            errors.extend(f"offers[{i}]: public privacy guard: {kind}" for _,kind in hits)
            continue
        name = offer.get("name")
        if isinstance(name, str) and name.strip():
            where = f"offers[{i}] {name!r}"
        missing = OFFER_FIELDS - offer.keys()
        unknown = offer.keys() - OFFER_FIELDS - META_FIELDS - VALUE_FIELDS - CLAIM_FIELDS
        if missing:
            errors.append(f"{where}: missing fields {sorted(missing)}")
        if unknown:
            errors.append(f"{where}: unknown fields (schema v{SCHEMA_VERSION}) {sorted(unknown)}")

        for field in TEXT_FIELDS:
            value = offer.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{where}: {field} must be a non-empty string")
            elif "<" in value or ">" in value:
                # index.html injects these fields via innerHTML unescaped.
                errors.append(f"{where}: {field} must not contain '<' or '>' "
                              "(index.html renders it via innerHTML)")

        status = offer.get("status")
        if status not in STATUSES:
            errors.append(f"{where}: status must be one of {STATUSES}, got {status!r}")

        url_error = check_url(offer.get("evidence_url"))
        if url_error:
            errors.append(f"{where}: {url_error}")
        elif offer["evidence_url"] in seen_urls:
            warnings.append(f"{where}: evidence_url duplicates {seen_urls[offer['evidence_url']]}")
        else:
            seen_urls[offer["evidence_url"]] = where

        structured = META_FIELDS & offer.keys()
        if structured:
            if structured != META_FIELDS:
                errors.append(f"{where}: incomplete structured evidence fields")
            if offer.get("source_type") not in SOURCE_TYPES:
                errors.append(f"{where}: invalid source_type")
            if offer.get("source_access") not in SOURCE_ACCESS:
                errors.append(f"{where}: invalid source_access")
            if offer.get("category") not in CATEGORIES:
                errors.append(f"{where}: invalid category")
            evidence_date = offer.get("evidence_date")
            ed = parse_date(evidence_date)
            if evidence_date is not None and (ed is None or ed > today):
                errors.append(f"{where}: evidence_date must be a non-future date or null")
            if status == "verified" and (offer.get("source_type") != "first_hand" or ed is None):
                errors.append(f"{where}: verified requires first_hand source and evidence_date")
            exact, source = offer.get("deadline_at"), offer.get("deadline_source")
            if (exact is None) != (source is None):
                errors.append(f"{where}: exact deadline and deadline source must be paired")
            if exact is not None:
                try:
                    if not isinstance(exact, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", exact):
                        raise ValueError("format")
                    dt = datetime.fromisoformat(exact.replace("Z", "+00:00"))
                    if str(dt.date()) != offer.get("expires_at"):
                        raise ValueError("date mismatch")
                except ValueError:
                    errors.append(f"{where}: deadline_at must be UTC and match expires_at")
                if source is not None and check_url(source):
                    errors.append(f"{where}: invalid deadline_source")
            if status == "verified" and ed is not None and (today - ed).days > 45:
                warnings.append(f"{where}: structured evidence_date {ed} is >45 days old; re-verify")

        value_fields = VALUE_FIELDS & offer.keys()
        if value_fields:
            v, basis = offer.get("value_usd"), offer.get("value_basis")
            if value_fields != VALUE_FIELDS or (v is None) != (basis is None):
                errors.append(f"{where}: value_usd and value_basis must be paired")
            elif v is not None:
                if type(v) not in (int, float) or not 0 < v <= 100000000 or not math.isfinite(v):
                    errors.append(f"{where}: value_usd must be a finite positive amount")
                if basis not in VALUE_BASIS:
                    errors.append(f"{where}: invalid value_basis")
                if structured != META_FIELDS:
                    errors.append(f"{where}: structured provenance required for a ranked value")

        claim_fields = CLAIM_FIELDS & offer.keys()
        if claim_fields:
            if claim_fields != CLAIM_FIELDS or structured != META_FIELDS:
                errors.append(f"{where}: paired claim fields and structured evidence required")
            if offer.get("claim_route") not in CLAIM_ROUTES:
                errors.append(f"{where}: invalid claim_route")
            if offer.get("card_requirement") not in CARD_REQUIREMENTS:
                errors.append(f"{where}: invalid card_requirement")
            if offer.get("source_type") not in ("official_terms", "first_hand"):
                errors.append(f"{where}: claim requirements need primary evidence")

        expires_raw = offer.get("expires_at")
        expires = None
        if expires_raw is not None:
            expires = parse_date(expires_raw)
            if expires is None:
                errors.append(f"{where}: expires_at must be null or YYYY-MM-DD, "
                              f"got {expires_raw!r}")
        if expires is not None and status in ("verified", "pending"):
            if expires < today:
                (warnings if report_expired else errors).append(
                    f"{where}: status={status} but expires_at {expires} "
                    f"is before today {today}; mark it dead or re-verify")
            elif expires <= today + timedelta(days=7):
                warnings.append(f"{where}: status={status} expires {expires} (within 7 days)")

        if status == "verified" and isinstance(offer.get("evidence"), str):
            evidence_dates = [d for d in (parse_date(s) for s in
                              DATE_IN_TEXT_RE.findall(offer["evidence"])) if d]
            if not evidence_dates:
                warnings.append(f"{where}: verified but evidence cites no YYYY-MM-DD date")
            else:
                # Future dates can describe an advertised deadline, never a completed verification.
                past_dates = [d for d in evidence_dates if d <= today]
                if not past_dates:
                    errors.append(f"{where}: verified but all evidence dates are in the future")
                else:
                    if len(past_dates) != len(evidence_dates):
                        warnings.append(f"{where}: future evidence date ignored for freshness")
                    if (today - max(past_dates)).days > 45:
                        warnings.append(f"{where}: verified but latest non-future evidence date "
                                        f"{max(past_dates)} is >45 days old; re-verify")

        key = tuple(unicodedata.normalize("NFC", str(offer.get(k, "")).strip()).casefold() for k in ("provider", "name"))
        if all(key):
            if key in seen_keys:
                errors.append(f"{where}: duplicate provider+name, also at {seen_keys[key]}")
            else:
                seen_keys[key] = where

    return errors, warnings


def check_index_drift(data, index_text):
    """Warnings when index.html's static fallback disagrees with offers.json."""
    warnings = []
    if not isinstance(data, dict):
        return warnings
    generated = data.get("generated_at")
    date_match = re.findall(r'<time id="snapshot-date">([^<]*)</time>', index_text)
    if isinstance(generated, str) and date_match != [html.escape(generated, quote=True)]:
        warnings.append(f"index.html visible generated_at differs from {generated}; "
                        "static fallback / 'Last updated' may be stale")
    offers = data.get("offers")
    if not isinstance(offers, list):
        return warnings
    # Only the generated static offer-card block counts. Names in an embedded
    # JSON snapshot, footer, another offer's notes, or script do not prove a
    # fallback card exists. Match the generator's escaped heading exactly.
    blocks = re.findall(r"<!-- offers-start -->(.*?)<!-- offers-end -->", index_text, re.S)
    if len(blocks) != 1 or index_text.count("<!-- offers-start -->") != 1 or index_text.count("<!-- offers-end -->") != 1:
        warnings.append("index.html static fallback missing or ambiguous block")
        return warnings
    headings = set(re.findall(r'<article class="offer">\s*<h2>([^<]*) <span class="badge (?:dead|pending)">[^<]*</span></h2>', blocks[0]))
    for offer in offers:
        hits=[(field,privacy_issue("field",field) or privacy_issue(field,value)) for field,value in offer.items() if isinstance(field,str)]
        hits=[(field,kind) for field,kind in hits if kind]
        if hits:
            # Avoid leaking the record or sensitive field names in CI.
            errors.extend(f"offers[{i}]: public privacy guard: {kind}" for _,kind in hits)
            continue
        name = offer.get("name") if isinstance(offer, dict) else None
        if isinstance(name, str) and html.escape(name, quote=True) not in headings:
            warnings.append(f"index.html static fallback lacks offer {name!r}; "
                            "it would be missing if the fetch fails")
    return warnings


def self_test():
    """In-memory mutation tests; avoids a tests/ dir (see PR notes)."""
    today = date(2026, 12, 27)
    valid = {
        "schema_version": 1,
        "generated_at": "2026-12-27",
        "fail_closed_rule": "No evidence, no verified badge.",
        "status_legend": {"verified": "v", "pending": "p", "dead": "d"},
        "offers": [{
            "name": "Example credits", "provider": "Example",
            "amount": "$100", "status": "verified", "expires_at": None,
            "evidence": "Claimed first-hand on 2026-12-27; balance confirmed.",
            "evidence_url": "https://example.com/offer",
            "notes": "No card required.",
        }],
    }
    cases = [("valid document passes", valid, False)]

    def mutated(label, fn):
        doc = copy.deepcopy(valid)
        fn(doc)
        cases.append((label, doc, True))

    mutated("missing offer field", lambda d: d["offers"][0].pop("evidence"))
    mutated("unknown offer field (typo guard)",
            lambda d: d["offers"][0].update(expire_at="2027-01-01"))
    mutated("bad status", lambda d: d["offers"][0].update(status="available"))
    mutated("http evidence_url",
            lambda d: d["offers"][0].update(evidence_url="http://example.com"))
    mutated("javascript evidence_url",
            lambda d: d["offers"][0].update(evidence_url="javascript:alert(1)"))
    mutated("bad expires_at format",
            lambda d: d["offers"][0].update(expires_at="2027/01/01"))
    mutated("verified but already expired",
            lambda d: d["offers"][0].update(expires_at="2026-12-01"))
    mutated("duplicate provider+name",
            lambda d: d["offers"].append(copy.deepcopy(d["offers"][0])))
    mutated("HTML injection in name",
            lambda d: d["offers"][0].update(name="<script>alert(1)</script>"))
    mutated("generated_at in future", lambda d: d.update(generated_at="2027-01-01"))
    mutated("schema_version bump without validator update",
            lambda d: d.update(schema_version=2))
    mutated("empty offers", lambda d: d.update(offers=[]))

    failures = 0
    for label, doc, expect_error in cases:
        errors, _ = validate(doc, today)
        ok = bool(errors) == expect_error
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} self-test: {label}"
              + (f" -> {errors[0]}" if errors else ""))
    print(f"self-test: {len(cases) - failures}/{len(cases)} passed")
    return 0 if failures == 0 else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", default="offers.json")
    parser.add_argument("--index", default=None,
                        help="index.html to check static-fallback drift (warning only)")
    parser.add_argument("--today", default=None, help="override UTC today, YYYY-MM-DD")
    parser.add_argument("--max-stale-days", type=int, default=7)
    parser.add_argument("--strict-warnings", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    today = parse_date(args.today) if args.today else datetime.now(timezone.utc).date()
    if today is None:
        parser.error("--today must be YYYY-MM-DD")
    try:
        data = json.loads(Path(args.path).read_text(encoding="utf-8"),
                          object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"ERROR: cannot read/parse {args.path}: {exc}")
        return 2

    errors, warnings = validate(data, today, args.max_stale_days)
    if args.index:
        try:
            warnings += check_index_drift(data, Path(args.index).read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            print(f"ERROR: cannot read {args.index}: {exc}")
            return 2

    offers = data.get("offers") if isinstance(data, dict) else None
    if isinstance(offers, list):
        counts = {s: sum(1 for o in offers if isinstance(o, dict) and o.get("status") == s)
                  for s in STATUSES}
        print(f"{args.path}: {len(offers)} offers "
              f"(verified={counts['verified']} pending={counts['pending']} "
              f"dead={counts['dead']}), generated_at={data.get('generated_at')}, "
              f"today={today}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors or (args.strict_warnings and warnings):
        print(f"FAIL: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"PASS: 0 errors, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
