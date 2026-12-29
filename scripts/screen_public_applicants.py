#!/usr/bin/env python3
"""Read-only public applicant-route screening, never individual eligibility approval."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
from validate_offers import validate, parse_date, unique_object, reject_constant, META_FIELDS, guard_public_auxiliary
from intake_offers import identity
from review_existing_offers import record_hash
from report_offer_health import dt, cutoff

ROUTES = (
    "ordinary_account", "existing_subscription", "personal_review_explicit", "individual_project_explicit",
    "independent_research_explicit", "open_source_maintainer_or_project",
    "team_project_solo_unknown", "startup_required", "bootstrapped_product_review", "investor_backing_required",
    "business_email_required", "institutional_research_required",
    "specialized_project_required", "ambassador_activity_required", "data_sharing_required", "application_eligibility_unclear", "unreviewed_or_changed",
)
REG_FIELDS = {"provider", "name", "record_sha256", "applicant_route", "public_condition"}
def load(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
def fail(msg):
    raise ValueError(msg)
def source_ok(o):
    return o["source_type"] == "official_terms" and o["source_access"] == "public_source"
def screen(base_raw, registry_raw, now):
    if now.tzinfo is None: fail("explicit timezone required")
    now=dt(now.isoformat())
    base,registry=load(base_raw),load(registry_raw)
    errors,_=validate(base,now.date(),report_expired=True)
    if errors: fail("invalid catalogue: "+errors[0])
    if any(not META_FIELDS.issubset(o) for o in base["offers"]): fail("structured source metadata required")
    if not isinstance(registry,dict) or set(registry)!={"schema_version","routes"} or type(registry["schema_version"]) is not int or registry["schema_version"]!=1 or not isinstance(registry["routes"],list):
        fail("invalid registry")
    by_key={identity(o):o for o in base["offers"]}; refs={}
    for r in registry["routes"]:
        if not isinstance(r,dict) or set(r)!=REG_FIELDS or not all(isinstance(x,str) and x.strip() for x in r.values()):fail("invalid route fields")
        guard_public_auxiliary(r)
        k=identity(r)
        if k in refs or k not in by_key or not source_ok(by_key[k]):fail("duplicate/missing/private route record")
        if r["applicant_route"] not in ROUTES[:-1] or len(r["record_sha256"])!=64 or any(c not in '0123456789abcdef' for c in r["record_sha256"]):fail("invalid route or record pin")
        refs[k]=r
    eligible=[]; excluded={"without_reviewed_value":0,"expired_or_stale":0}
    for k,o in by_key.items():
        if not source_ok(o) or o["status"]!="pending":continue
        v=o.get("value_usd")
        if not isinstance(v,(int,float)) or type(v) is bool or v<100:
            excluded["without_reviewed_value"]+=1;continue
        end=cutoff(o);day=parse_date(o["evidence_date"])
        if (end is not None and now>=end) or day is None or (now.date()-day).days>7:
            excluded["expired_or_stale"]+=1;continue
        h=record_hash(o); ref=refs.get(k)
        trusted=ref is not None and ref["record_sha256"]==h
        eligible.append({"provider":o["provider"],"name":o["name"],"applicant_route":ref["applicant_route"] if trusted else "unreviewed_or_changed",
          "public_condition":ref["public_condition"] if trusted else "No matching reviewed route for current record; recheck before classification.",
          "category":o["category"],"card_requirement":o.get("card_requirement","unknown"),"claim_route":o.get("claim_route"),
          "value_usd":v,"value_basis":o["value_basis"],"record_sha256":h,"evidence_date":o["evidence_date"],"public_source":o["evidence_url"],
          "individual_eligibility":"not_established","not_claimed":True})
    eligible.sort(key=lambda x:(ROUTES.index(x["applicant_route"]),x["provider"].casefold(),x["name"].casefold()))
    return {"mode":"PUBLIC_ROUTE_SCREEN_NOT_ELIGIBILITY","executor":"Dot (OpenAI personal AI assistant)","as_of":now.isoformat(),"catalogue_sha256":hashlib.sha256(base_raw).hexdigest(),
       "registry_sha256":hashlib.sha256(registry_raw).hexdigest(),"count":len(eligible),"groups":{k:sum(x["applicant_route"]==k for x in eligible) for k in ROUTES},
       "excluded_public_pending":excluded,"records":eligible,"note":"Groups describe public prerequisites, not personal access or approved funding. Never apply, contact, register, claim or bill automatically."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalogue");p.add_argument("--registry",required=True);p.add_argument("--at",required=True);a=p.parse_args()
    try:print(json.dumps(screen(Path(a.catalogue).read_bytes(),Path(a.registry).read_bytes(),dt(a.at)),ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
