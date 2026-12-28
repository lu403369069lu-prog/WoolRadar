#!/usr/bin/env python3
"""Dot: bounded machine-readable receipt of this public catalogue review.

Artifact creation is not job success, delivery, eligibility, or offer accuracy.
External reviewer must read the terminal CI job and download/recompute the
receipt against exact checked-out source. No credentials, users, raw page text,
private ledgers, or environment dump enter this artifact.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys
from pathlib import Path
from intake_offers import load
from public_core_review import screen
from probe_public_sources import report as probe_report, PAGE_LIMIT
from report_offer_health import dt

EVENTS={"pull_request","push","schedule","workflow_dispatch"}
NETWORK={"schedule","workflow_dispatch"}
INPUTS=("offers.json","scripts/public-core-reviews.json","scripts/public-source-watch.json","index.html","offer-status.js")
MODE="BOUNDED_PUBLIC_LIVENESS_NOT_TERMS_OR_ACCOUNT_VERIFICATION"
RESULTS={"robots_unavailable_or_unrecognized_no_page_request","robots_disallows_no_page_request","robots_pacing_requires_manual_review_no_page_request","empty_200_unknown","unexpected_content_type_unknown","public_response_received_terms_unverified","page_not_readable_unknown_no_retry"}
PROBE_FIELDS={"provider","name","public_document","record_sha256","robots_http_status","page_http_status","page_fingerprint","fingerprint_kind","bytes_hashed","availability","result"}
PROBE_TOP={"executor","mode","as_of","catalogue_sha256","watch_sha256","due_count","selected_count","skipped_in_returned_queue","omitted_by_queue_limit","network_enabled","items","note"}
def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def req(v,msg):
    if not v:raise ValueError(msg)
def hexval(v,n):return isinstance(v,str) and re.fullmatch("[0-9a-f]{%d}"%n,v) is not None
def num(v):return type(v) is int and v>=0
def status(v):return v is None or type(v) is int and 100<=v<=599

def reduce_probe(raw,base,watch,at):
    p=load(raw);expected=probe_report(base,watch,at,False)
    req(isinstance(p,dict) and set(p)==PROBE_TOP and p["mode"]==MODE and p["network_enabled"] is True and p["executor"]==expected["executor"] and p["note"]==expected["note"],"invalid scheduled probe envelope")
    for k in ("as_of","catalogue_sha256","watch_sha256","due_count","selected_count","skipped_in_returned_queue","omitted_by_queue_limit"):
        req(type(p[k]) is type(expected[k]) and p[k]==expected[k],"probe scope, timestamp or count mismatch")
    req(isinstance(p["items"],list) and len(p["items"])==p["selected_count"]<=2,"probe row coverage mismatch")
    req(p["due_count"]==p["selected_count"]+p["skipped_in_returned_queue"]+p["omitted_by_queue_limit"],"probe due coverage accounting mismatch")
    rows=[]
    for row,exp in zip(p["items"],expected["items"]):
        req(isinstance(row,dict) and set(row)==PROBE_FIELDS,"unexpected probe field")
        req(all(row[k]==exp[k] for k in ("provider","name","public_document","record_sha256")),"probe source identity mismatch")
        kind=row["result"]
        req(isinstance(kind,str) and kind in RESULTS and row["availability"]=="not_verified" and status(row["robots_http_status"]) and status(row["page_http_status"]) and num(row["bytes_hashed"]) and row["bytes_hashed"]<=PAGE_LIMIT,"invalid probe outcome")
        used=kind=="public_response_received_terms_unverified"
        if used:
            req(row["robots_http_status"]==row["page_http_status"]==200 and hexval(row["page_fingerprint"],64) and row["bytes_hashed"]>0 and row["fingerprint_kind"] in {"bounded_prefix_sha256","response_body_sha256"},"invalid probe fingerprint")
            if row["fingerprint_kind"]=="bounded_prefix_sha256":req(row["bytes_hashed"]==PAGE_LIMIT,"invalid bounded prefix length")
        else:
            req(row["page_fingerprint"] is None and row["fingerprint_kind"] is None and row["bytes_hashed"]==0,"unknown probe cannot carry body fingerprint")
            if kind.startswith("robots_"):
                req(row["page_http_status"] is None,"robots skip cannot report page status")
                if kind!="robots_unavailable_or_unrecognized_no_page_request":req(row["robots_http_status"]==200,"parsed robots rule requires HTTP 200")
            elif kind in {"empty_200_unknown","unexpected_content_type_unknown"}:req(row["robots_http_status"]==row["page_http_status"]==200,"invalid HTTP 200 result")
            else:req(row["robots_http_status"]==200 and row["page_http_status"]!=200,"invalid unreadable page status")
        # Only these known typed values; never arbitrary fields/note/raw text.
        rows.append({k:row[k] for k in sorted(PROBE_FIELDS)})
    # HTTP reachability and scan coverage are separate. A bounded prefix
    # digest is not a whole response, and a complete response is not a whole
    # site, a semantic terms review, or an account/eligibility check.
    coverage={
        "due_records":p["due_count"],
        "selected_records":p["selected_count"],
        "not_selected_records":p["skipped_in_returned_queue"]+p["omitted_by_queue_limit"],
        "robots_only_records":sum(x["result"].startswith("robots_") for x in rows),
        "reported_page_attempt_records":sum(not x["result"].startswith("robots_") for x in rows),
        "full_response_fingerprint_records":sum(x["fingerprint_kind"]=="response_body_sha256" for x in rows),
        "bounded_prefix_fingerprint_records":sum(x["fingerprint_kind"]=="bounded_prefix_sha256" for x in rows),
        "page_attempt_no_fingerprint_records":sum(not x["result"].startswith("robots_") and x["page_fingerprint"] is None for x in rows),
        "terms_verified_records":0,
        "account_verified_records":0,
    }
    req(coverage["selected_records"]==coverage["robots_only_records"]+coverage["reported_page_attempt_records"] and coverage["reported_page_attempt_records"]==coverage["full_response_fingerprint_records"]+coverage["bounded_prefix_fingerprint_records"]+coverage["page_attempt_no_fingerprint_records"],"probe outcome accounting mismatch")
    return {"state":"bounded_observation_recorded_not_availability","report_sha256":digest(raw),"coverage":coverage,
            **{k:p[k] for k in ("due_count","selected_count","skipped_in_returned_queue","omitted_by_queue_limit")},"items":rows}

def make(root,at,event,sha,tree,run_id,attempt,probe_raw=None):
    req(event in EVENTS and hexval(sha,40) and hexval(tree,40) and isinstance(run_id,str) and re.fullmatch("[1-9][0-9]{0,19}",run_id) and type(attempt) is int and 1<=attempt<=10000,"invalid run identity")
    req((event in NETWORK)==(probe_raw is not None),"scheduled/manual probe required; PR/push probe prohibited")
    raw={k:(root/k).read_bytes() for k in INPUTS}
    result=screen(load(raw["offers.json"]),raw["scripts/public-core-reviews.json"],at)
    core=result["summary"]
    req(sum(core.values())+result["outside_core_or_nonpublic"]==result["total"],"core coverage mismatch")
    probe=reduce_probe(probe_raw,raw["offers.json"],raw["scripts/public-source-watch.json"],at) if probe_raw is not None else {"state":"not_requested_for_this_event"}
    return {"schema_version":1,"executor":"Dot (OpenAI personal AI assistant)","state":"public_review_artifact_generated_not_job_or_delivery_verified",
            "run":{"event":event,"run_id":run_id,"attempt":attempt,"checkout_sha":sha,"tree_sha":tree,"as_of":at.isoformat()},
            "scope":"Public catalogue and bounded public-source diagnostic only; not a grant, account, genuine model-runtime, complete web scan, or job-success proof.",
            "input_sha256":{k:digest(v) for k,v in raw.items()},"core":{"catalogue_count":result["total"],"outside_core_or_nonpublic":result["outside_core_or_nonpublic"],"counts":core,"public_screen_sha256":digest(canonical(result["records"]))},"liveness":probe}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--at",required=True);p.add_argument("--event",required=True);p.add_argument("--sha",required=True);p.add_argument("--tree",required=True);p.add_argument("--run-id",required=True);p.add_argument("--attempt",required=True,type=int);p.add_argument("--probe-file",type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--check",action="store_true")
    a=p.parse_args()
    try:
        doc=make(a.root,dt(a.at),a.event,a.sha,a.tree,a.run_id,a.attempt,a.probe_file.read_bytes() if a.probe_file else None)
        if a.check:
            req(canonical(load(a.output.read_bytes()))==canonical(doc),"receipt content or identity mismatch")
            print("Verified public review receipt SHA256:",digest(a.output.read_bytes()))
        else:
            # No overwriting stale artifact, no upload after failure/partial.
            with a.output.open("xb") as f:f.write(json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2).encode()+b"\n")
            print("Generated public review receipt SHA256:",digest(a.output.read_bytes()))
        return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:
        # Never echo unexpected content, paths, or untrusted payloads.
        print("ERROR: public review receipt rejected",type(e).__name__,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
