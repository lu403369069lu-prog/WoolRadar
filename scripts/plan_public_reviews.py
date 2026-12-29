#!/usr/bin/env python3
"""Dot: plan public evidence re-checks, without fetching, modifying or claiming."""
from __future__ import annotations
import argparse, hashlib, json, sys
from datetime import timedelta
from pathlib import Path
from validate_offers import validate, parse_date, check_url, privacy_issue, unique_object, reject_constant, META_FIELDS
from intake_offers import identity
from review_existing_offers import record_hash
from report_offer_health import dt, cutoff
from public_candidate_holds import DEFAULT as DEFAULT_HOLDS,validated as validate_holds,reject_pending

WATCH_FIELDS={"provider","name","next_review_on","reason","additional_urls"}
def read_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
def reject(msg):
    raise ValueError(msg)
def is_public_pending(o):
    return o["source_type"]=="official_terms" and o["source_access"]=="public_source" and o["status"]=="pending"
def plan(base_raw, watch_raw, now, limit=50, holds_raw=None):
    if type(limit) is not int or not 1<=limit<=500:reject("limit must be 1–500")
    if now.tzinfo is None:reject("explicit timezone required")
    now=dt(now.isoformat())
    data,watch=read_json(base_raw),read_json(watch_raw)
    errors,_=validate(data,now.date(),report_expired=True)
    if errors:reject("invalid catalogue: "+errors[0])
    if any(not META_FIELDS.issubset(o) for o in data["offers"]):reject("structured source metadata required")
    if not isinstance(watch,dict) or set(watch)!={"schema_version","watch"} or type(watch["schema_version"]) is not int or watch["schema_version"]!=1 or not isinstance(watch["watch"],list):reject("invalid watch registry")
    indexes={identity(o):o for o in data["offers"]};watches={}
    for entry in watch["watch"]:
        if not isinstance(entry,dict) or set(entry)!=WATCH_FIELDS:reject("invalid watch fields")
        if not all(isinstance(entry[k],str) and entry[k].strip() for k in ("provider","name","reason")):reject("invalid watch identity/reason")
        k=identity(entry)
        if k in watches or k not in indexes:reject("duplicate or missing watch identity")
        o=indexes[k]
        # A previously public pending record can later become dead; don't revive it.
        # Public-source official records only, including retained dead history.
        if o["source_type"]!="official_terms" or o["source_access"]!="public_source":reject("watch registry must not include private/login/first-hand records")
        next_date=parse_date(entry["next_review_on"])
        urls=entry["additional_urls"]
        # The plan is printed in public CI logs even before a network probe.
        # All watch rows, including future ones, must pass the same public
        # privacy boundary as the catalogue. URLs belong only in additional_urls.
        if (any(privacy_issue(k,entry[k]) for k in ("provider","name","reason"))
                or privacy_issue("evidence_url",entry["reason"])
                or "https://" in entry["reason"].casefold() or "http://" in entry["reason"].casefold()
                or isinstance(urls,list) and any(privacy_issue("evidence_url",url) for url in urls)):
            reject("public watch privacy guard")
        if next_date is None or not isinstance(urls,list) or not 1<=len(urls)<=5 or any(check_url(x) for x in urls) or len(set(urls))!=len(urls):reject("invalid watch review date or sources")
        watches[k]=(entry,next_date)
    out=[]
    for k,o in indexes.items():
        if not is_public_pending(o):continue
        end=cutoff(o);day=parse_date(o["evidence_date"]);age=(now.date()-day).days if day else None
        w,wdate=watches.get(k,(None,None));reasons=[];priority=99
        if end is not None and now>=end:
            reasons.append("recorded deadline reached; consider reviewed closure");priority=0
        elif end is not None and now<end<=now+timedelta(days=7):
            reasons.append("recorded deadline within 7 days; check actual terms");priority=1
        if wdate is not None and wdate<=now.date():
            reasons.append("source watch due: "+w["reason"]);priority=min(priority,2)
        if age is None or age>7:
            reasons.append("public evidence date unknown or >7 UTC days old");priority=min(priority,3)
        if not reasons:continue
        urls=[o["evidence_url"]]
        if o["deadline_source"] and o["deadline_source"] not in urls:urls.append(o["deadline_source"])
        if w:
            for url in w["additional_urls"]:
                if url not in urls:urls.append(url)
        out.append({"priority":priority,"provider":o["provider"],"name":o["name"],"category":o["category"],"record_sha256":record_hash(o),
                    "recorded_deadline_utc":end.isoformat() if end else None,
                    "deadline_precision":"exact_utc" if o["deadline_at"] else "date_only_utc_day_end" if o["expires_at"] else "unknown",
                    "evidence_date":o["evidence_date"],"evidence_age_days":age,
                    "reviewed_nominal_value_usd":o.get("value_usd"),"value_basis":o.get("value_basis"),"reasons":reasons,"public_sources":urls,
                    "suggested_action":"review_for_closure" if priority==0 else "review_public_terms",
                    "not_claimed":True})
    out.sort(key=lambda x:(x["priority"],x["recorded_deadline_utc"] or "9999",-(x["evidence_age_days"] if x["evidence_age_days"] is not None else 999999),x["provider"].casefold(),x["name"].casefold()))
    result={"executor":"Dot (OpenAI personal AI assistant)","as_of":now.isoformat(),"base_sha256":hashlib.sha256(base_raw).hexdigest(),
            "watch_sha256":hashlib.sha256(watch_raw).hexdigest(),"mode":"READ_ONLY_REVIEW_QUEUE_NOT_ACCOUNT_CHECK",
            "eligible_public_pending":sum(is_public_pending(o) for o in data["offers"]),"due_count":len(out),"returned_count":min(limit,len(out)),
            "omitted_by_limit":max(0,len(out)-limit),"items":out[:limit],"note":"Re-read official public sources; never auto-claim, close, refresh, post or send private data. A queue entry is not verification."}
    if holds_raw is not None:
        # Held sources are manual re-review work only, never candidates and
        # never automatic liveness calls or promotion when a date passes.
        holds=validate_holds(holds_raw,now.date())
        for offer in data["offers"]:reject_pending(offer,holds)
        due=[h for h,_,_ in holds if parse_date(h["recheck_on"])<=now.date()]
        due.sort(key=lambda h:(h["recheck_on"],h["id"]))
        result["hold_review"]={"registry_sha256":hashlib.sha256(holds_raw).hexdigest(),
          "hold_count":len(holds),"due_count":len(due),"returned_count":min(limit,len(due)),
          "omitted_by_limit":max(0,len(due)-limit),
          "items":[{"id":h["id"],"provider":h["provider_aliases"][0],"state":h["state"],"scope":h["scope"],"reviewed_on":h["reviewed_on"],"recheck_on":h["recheck_on"],"reason":h["reason"],"current_evidence_url":h["current_evidence_url"],"release_condition":h["release_condition"],"hold_remains":True,"suggested_action":"manual_recheck_without_auto_release"} for h in due[:limit]],
          "note":"Separate from candidate queue. Recheck target is not reopening; no automatic network probe, claim or release."}
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("catalogue");p.add_argument("--watch",required=True);p.add_argument("--at",required=True);p.add_argument("--limit",type=int,default=50);p.add_argument("--holds",default=str(DEFAULT_HOLDS));a=p.parse_args()
    try:
        result=plan(Path(a.catalogue).read_bytes(),Path(a.watch).read_bytes(),dt(a.at),a.limit,Path(a.holds).read_bytes())
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
