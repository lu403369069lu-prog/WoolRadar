#!/usr/bin/env python3
"""Dot: stage hash-pinned review of existing public offers without reviving history.

Operator verifies source terms; this offline program cannot establish provider
identity or account entitlement. It only stages a new catalogue and an audit
receipt; never sends, writes base, claims, or publishes anything.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from validate_offers import validate, parse_date, check_url, unique_object, reject_constant, META_FIELDS, CLAIM_FIELDS, guard_public_auxiliary
from intake_offers import identity, canonical_source
from report_offer_health import cutoff, dt

TOP={"base_sha256","reviewed_at","changes"}
COMMON={"provider","name","old_sha256","action","reason"}
REFRESH=COMMON|{"new_evidence","new_notes","new_source","new_amount","value_usd","value_basis","expires_at","deadline_at","deadline_source"}
DEAD=COMMON
def digest(b):return hashlib.sha256(b).hexdigest()
def record_hash(o):
    return digest(json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode())
def reject(reason):raise ValueError(reason)
def parse(raw):return json.loads(raw.decode("utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
def exact(obj,keys,label):
    if not isinstance(obj,dict) or set(obj)!=keys:reject(f"{label}: unexpected/missing fields")
def reviewed_url(url,hosts,label):
    if check_url(url) or urlsplit(url).hostname.casefold() not in hosts:reject(f"{label}: unreviewed source URL")
def stage(base_raw,packet_raw,asof,hosts):
    if asof.tzinfo is None:reject("as-of must have timezone")
    asof=asof.astimezone(timezone.utc)
    base=parse(base_raw);packet=parse(packet_raw)
    exact(packet,TOP,"packet")
    if packet["base_sha256"]!=digest(base_raw):reject("base hash mismatch; re-review changes")
    reviewed=dt(packet["reviewed_at"])
    if reviewed>asof or (asof-reviewed).total_seconds()>7*86400:reject("future or stale review timestamp")
    if reviewed.date()<parse_date(base["generated_at"]):reject("review predates base snapshot")
    errors,_=validate(base,asof.date(),report_expired=True)
    if errors:reject("base malformed: "+errors[0])
    if any(not META_FIELDS.issubset(o) for o in base["offers"]):reject("structured provenance required")
    changes=packet["changes"]
    if not isinstance(changes,list) or not 1<=len(changes)<=50:reject("1–50 changes required")
    hosts={h.casefold() for h in hosts}
    out=copy.deepcopy(base);indexes={identity(o):i for i,o in enumerate(out["offers"])};seen=set();events=[]
    for i,c in enumerate(changes):
        if not isinstance(c,dict):reject(f"change {i}: invalid object")
        action=c.get("action")
        if action=="refresh_public_terms":exact(c,REFRESH|CLAIM_FIELDS if CLAIM_FIELDS & c.keys() else REFRESH,f"change {i}")
        elif action=="close_known_deadline":exact(c,DEAD,f"change {i}")
        else:reject(f"change {i}: unsupported action")
        if not all(isinstance(c[k],str) and c[k].strip() for k in ("provider","name","old_sha256","reason")):reject(f"change {i}: invalid identity or reason")
        guard_public_auxiliary(c)
        key=identity(c)
        if key in seen or key not in indexes:reject(f"change {i}: duplicate or missing record")
        seen.add(key);index=indexes[key];before=out["offers"][index]
        if record_hash(before)!=c["old_sha256"]:reject(f"change {i}: record changed; re-review")
        if before["status"]=="dead":reject(f"change {i}: dead records cannot be reopened or rewritten")
        old_end=cutoff(before)
        if action=="close_known_deadline":
            if old_end is None or reviewed<old_end:reject(f"change {i}: recorded deadline not reached")
            after={**before,"status":"dead","notes":before["notes"]+" Catalogue marked expired by recorded deadline on "+str(reviewed.date())+" UTC; existing evidence retained. "+c["reason"]}
        else:
            if before["status"]!="pending" or before["source_type"]!="official_terms" or before["source_access"]!="public_source":reject(f"change {i}: refresh only pending public official terms; cannot overwrite first-hand or private evidence")
            if old_end is not None and reviewed>=old_end:reject(f"change {i}: expired record cannot silently become a renewed campaign")
            prior_date=parse_date(before["evidence_date"])
            if prior_date is not None and reviewed.date()<prior_date:reject(f"change {i}: evidence date moved backwards")
            reviewed_url(c["new_source"],hosts,"official")
            next_source=canonical_source(c["new_source"])
            for j,other in enumerate(out["offers"]):
                if j!=index and identity(other)[0]==key[0] and canonical_source(other["evidence_url"])==next_source:reject(f"change {i}: possible duplicate campaign; separate review required")
            if c["deadline_source"] is not None:reviewed_url(c["deadline_source"],hosts,"deadline")
            after={**before,"amount":c["new_amount"],"evidence":c["new_evidence"],"notes":c["new_notes"],"evidence_url":c["new_source"],"evidence_date":str(reviewed.date()),"expires_at":c["expires_at"],"deadline_at":c["deadline_at"],"deadline_source":c["deadline_source"],"value_usd":c["value_usd"],"value_basis":c["value_basis"]}
            if CLAIM_FIELDS & before.keys() and not CLAIM_FIELDS.issubset(c):
                reject(f"change {i}: annotated claim requirements must be explicitly reviewed")
            if CLAIM_FIELDS.issubset(c):
                after.update({k:c[k] for k in CLAIM_FIELDS})
            # Changed deadlines on the same campaign require manual reconciliation;
            # this entry point cannot extend or erase an established deadline.
            if any(before[k]!=after[k] for k in ("expires_at","deadline_at","deadline_source")):reject(f"change {i}: changed deadline requires separate campaign review")
        if after==before:reject(f"change {i}: no meaningful record update")
        errs,_=validate({**base,"offers":[after]},asof.date(),report_expired=True)
        if errs:reject(f"change {i} invalid: "+errs[0])
        out["offers"][index]=after
        events.append({"action":action,"provider":before["provider"],"name":before["name"],"reason":c["reason"],"before_sha256":record_hash(before),"after_sha256":record_hash(after),"before":before,"after":after})
    out["generated_at"]=str(max(parse_date(base["generated_at"]),reviewed.date()))
    # A normal publish validator must pass. If additional active records have
    # expired, the operator needs to include all appropriate close reviews.
    errs,warnings=validate(out,asof.date())
    if errs:reject("result requires further review: "+errs[0])
    # The date-only validator cannot see exact intraday deadline cutoffs.
    for o in out["offers"]:
        end=cutoff(o)
        if o["status"]!="dead" and end is not None and asof>=end:reject("result contains unresolved exact deadline: "+o["name"])
    payload=(json.dumps(out,ensure_ascii=False,indent=2)+"\n").encode()
    receipt={"executor":"Dot (OpenAI personal AI assistant)","status":"STAGED_NOT_PUBLISHED","base_sha256":digest(base_raw),"packet_sha256":digest(packet_raw),"candidate_sha256":digest(payload),"reviewed_at":reviewed.isoformat(),"as_of":asof.isoformat(),"events":events,"warnings":warnings}
    return payload,receipt
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("base","packet","output","receipt","as-of"):p.add_argument("--"+arg,required=True)
    p.add_argument("--trusted-host",action="append",default=[])
    a=p.parse_args()
    try:
        base,packet,out,receipt=map(Path,(a.base,a.packet,a.output,a.receipt))
        if len({x.resolve() for x in (base,packet,out,receipt)})!=4 or out.exists() or receipt.exists():reject("distinct paths; never overwrite")
        payload,meta=stage(base.read_bytes(),packet.read_bytes(),dt(a.as_of),a.trusted_host)
        created=[]
        try:
            with out.open("xb") as f:created.append(out);f.write(payload)
            with receipt.open("x",encoding="utf-8") as f:created.append(receipt);f.write(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
        except OSError:
            for f in created:f.unlink(missing_ok=True)
            raise
        print("STAGED",len(meta["events"]),"reviewed changes; no publication")
        return 0
    except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError) as e:
        print("REJECTED:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
