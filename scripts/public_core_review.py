#!/usr/bin/env python3
"""Read-only strict public-source screen for personal frontier-model API credits.

This is not an account check, model authentication, an application, or a claim.
Classification is explicit per exact catalogue record; never infer a vendor
from an API-compatible path or model label, or mainland eligibility from silence.
"""
from __future__ import annotations
import argparse,json,re,sys
from datetime import timezone
from pathlib import Path
from urllib.parse import urlsplit
from intake_offers import identity,load
from report_offer_health import dt,health
from review_existing_offers import record_hash
from validate_offers import validate,parse_date,check_url,privacy_issue

DIMENSIONS=("personal_no_company","no_passport","mainland_api","upstream_model","general_api_credit_100")
STATES={"supported","excluded","unverified"}
VENDORS={"OpenAI","Anthropic","Google"}
UPSTREAM_HOSTS={
 "OpenAI":{"openai.com","www.openai.com","help.openai.com","developers.openai.com","platform.openai.com"},
 "Anthropic":{"anthropic.com","www.anthropic.com","support.anthropic.com","docs.anthropic.com","platform.claude.com","support.claude.com"},
 "Google":{"google.com","ai.google.dev","cloud.google.com","developers.google.com","support.google.com"},
}
# Only public first-party applicant/offer/service docs already independently
# identified for this catalogue. Adding a new provider requires explicit review.
HOSTS={
 "OpenAI":UPSTREAM_HOSTS["OpenAI"],
 "Sail Research":{"sailresearch.com","www.sailresearch.com","docs.sailresearch.com"},
 "Requesty":{"requesty.ai","www.requesty.ai","docs.requesty.ai"},
 "Runware":{"runware.ai","www.runware.ai"},
 "OpenRouter":{"openrouter.ai","www.openrouter.ai"},
 "Baseten":{"baseten.co","www.baseten.co","docs.baseten.co"},
 "DGrid":{"dgrid.ai","docs.dgrid.ai"},
 "Wiro":{"wiro.ai"},
}
REVIEW_FIELDS={"provider","name","record_sha256","reviewed_on","checks","vendor","upstream_source"}
CHECK_FIELDS={"state","source","reason"}

def source_ok(url,hosts):
    if not isinstance(url,str) or check_url(url) or privacy_issue("evidence_url",url):return False
    u=urlsplit(url)
    # Do not accept invitation codes, keys, user-specific query URLs or fragments.
    return u.hostname in hosts and not u.query and not u.fragment and u.port in (None,443)

def review_index(data,raw,now):
    reg=load(raw)
    if not isinstance(reg,dict) or set(reg)!={"schema_version","reviews"} or type(reg["schema_version"]) is not int or reg["schema_version"]!=1 or not isinstance(reg["reviews"],list) or len(reg["reviews"])>500:
        raise ValueError("invalid core review registry")
    offers={identity(o):o for o in data["offers"]}
    out={}
    for r in reg["reviews"]:
        if not isinstance(r,dict) or set(r)!=REVIEW_FIELDS or not all(isinstance(r[k],str) and 0<len(r[k])<=200 for k in ("provider","name","record_sha256","reviewed_on")):
            raise ValueError("invalid core review row")
        k=identity(r);o=offers.get(k);host=HOSTS.get(r["provider"],set());when=parse_date(r["reviewed_on"])
        if k in out or o is None or (o["provider"],o["name"])!=(r["provider"],r["name"]) or o["category"]!="model-api" or o["source_type"]!="official_terms" or o["source_access"]!="public_source" or not host or not re.fullmatch("[0-9a-f]{64}",r["record_sha256"]) or when is None or when>now.date():
            raise ValueError("invalid identity, source type, scope, pin or review date")
        checks=r["checks"]
        if not isinstance(checks,dict) or set(checks)!=set(DIMENSIONS):raise ValueError("missing core dimensions")
        for d in DIMENSIONS:
            c=checks[d]
            if not isinstance(c,dict) or set(c)!=CHECK_FIELDS or not isinstance(c["state"],str) or c["state"] not in STATES or not isinstance(c["reason"],str) or not 0<len(c["reason"].strip())<=1000:
                raise ValueError("invalid core review check")
            if privacy_issue("reason",c["reason"]):raise ValueError("core review contains nonpublic or sensitive evidence text")
            if c["source"] is None:
                if c["state"]!="unverified":raise ValueError("supported/excluded must have source")
            elif not source_ok(c["source"],host):raise ValueError("unreviewed source URL")
        if checks["upstream_model"]["state"]=="supported":
            vendor=r["vendor"]
            if vendor not in VENDORS or not source_ok(r["upstream_source"],UPSTREAM_HOSTS[vendor]):
                raise ValueError("upstream model confirmation requires named vendor and upstream official source")
        elif r["vendor"] is not None or r["upstream_source"] is not None:
            raise ValueError("unverified upstream cannot carry verified vendor metadata")
        out[k]=r
    return out

def screen(data,registry,now):
    if now.tzinfo is None:raise ValueError("explicit timezone required")
    now=now.astimezone(timezone.utc)
    errors,_=validate(data,now.date(),report_expired=True)
    if errors:raise ValueError(errors[0])
    index=review_index(data,registry,now)
    result=[];outside=0
    for o in data["offers"]:
        if o["category"]!="model-api":outside+=1;continue
        # Avoid exporting even metadata from account or nonpublic records.
        if o["source_type"]!="official_terms" or o["source_access"]!="public_source":outside+=1;continue
        r=index.get(identity(o));h=health(o,now)
        fresh=(r is not None and r["record_sha256"]==record_hash(o) and (now.date()-parse_date(r["reviewed_on"])).days<=7 and h["health"]=="official_terms_read_not_claimed")
        if fresh:
            checks=r["checks"];missing=[d for d in DIMENSIONS if checks[d]["state"]=="unverified"];blocked=[d for d in DIMENSIONS if checks[d]["state"]=="excluded"]
        else:
            checks={};missing=list(DIMENSIONS);blocked=[]
        # Floor must be grounded in a grant/advertised direct credit, not a
        # maximum, list price, hypothetical usage equivalent or typical offer.
        # A reviewed maximum cannot become a floor just because a user wants $100.
        floor_ok=o.get("value_basis") in {"direct_credit","reviewed_credit"} and type(o.get("value_usd")) in (int,float) and o["value_usd"]>=100
        if not floor_ok and "general_api_credit_100" not in missing+blocked:
            missing.append("general_api_credit_100")
        if h["health"] in ("historical_dead","expired_by_known_deadline"):
            state="expired"
        elif blocked:state="excluded"
        elif missing or not fresh:state="unverified"
        else:state="public_terms_candidate"
        row={"provider":o["provider"],"name":o["name"],"nominal_value_usd":o.get("value_usd"),
             "value_basis":o.get("value_basis"),"official_source":o["evidence_url"],"evidence_date":o.get("evidence_date"),
             "expiry_utc":h["deadline_utc"],"card_requirement":o.get("card_requirement","unknown"),
             "screen":state,"reviewed_on":r["reviewed_on"] if fresh else None,
             "vendor":r["vendor"] if fresh else None,"upstream_source":r["upstream_source"] if fresh else None,"blocked":blocked,"unverified":missing,"checks":checks}
        result.append(row)
    rank={"public_terms_candidate":0,"unverified":1,"excluded":2,"expired":3}
    result.sort(key=lambda r:(rank[r["screen"]],r["card_requirement"]!="not_required",r["provider"].casefold(),r["name"]))
    counts={s:sum(r["screen"]==s for r in result) for s in rank}
    return {"executor":"Dot (OpenAI personal AI assistant)","at":now.isoformat(),"read_only":True,
            "scope":"Current official public model-API terms only. No account, model runtime or grant award verified.",
            "total":len(data["offers"]),"outside_core_or_nonpublic":outside,"summary":counts,"records":result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--registry",required=True);p.add_argument("--at",required=True)
    p.add_argument("--summary",action="store_true",help="Print aggregate counts only")
    a=p.parse_args()
    try:
        data=load(Path(a.file).read_bytes());r=screen(data,Path(a.registry).read_bytes(),dt(a.at))
        if a.summary:r={k:v for k,v in r.items() if k!="records"}
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
