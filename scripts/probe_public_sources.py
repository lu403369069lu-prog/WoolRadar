#!/usr/bin/env python3
"""Bounded public liveness diagnostics; never verify offer/terms/account eligibility."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, time
from pathlib import Path
from http.client import HTTPException
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from plan_public_reviews import plan
from report_offer_health import dt

# Only reviewed exact public documentation URLs. Never dereference arbitrary
# catalogue URLs or login/account pages, and never follow redirects.
ALLOW={
    ("replit","holiday two-month pro offer"):"https://replit.com/holiday-promo-2026",
    ("devin","free with chatgpt promotion"):"https://docs.devin.ai/admin/billing/chatgpt",
}
UA="WoolRadar-PublicReview"
ROBOTS_LIMIT=65536
PAGE_LIMIT=262144
TIMEOUT=6
MAX_HOSTS=2

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(url,limit):
    # Target must be in the exact reviewed URL set (or corresponding robots URL).
    allowed=set(ALLOW.values())|{f"https://{urlsplit(x).hostname}/robots.txt" for x in ALLOW.values()}
    if url not in allowed or limit not in (ROBOTS_LIMIT,PAGE_LIMIT):raise ValueError("not an allowed public probe")
    headers={"User-Agent":UA,"Accept":"text/html,text/plain;q=0.9,*/*;q=0.1","Accept-Encoding":"identity"}
    req=Request(url,headers=headers,method="GET")
    started=time.monotonic()
    try:
        with build_opener(NoRedirect()).open(req,timeout=TIMEOUT) as response:
            raw=bytearray()
            while len(raw)<=limit:
                if time.monotonic()-started>TIMEOUT:return None,"",b"",False
                part=response.read1(min(8192,limit+1-len(raw)))
                if not part:break
                raw.extend(part)
            if time.monotonic()-started>TIMEOUT:return None,"",b"",False
            return response.status,response.headers.get("Content-Type",""),bytes(raw[:limit]),len(raw)>limit
    except HTTPError as e:
        # Do not read denial or redirect body, follow any redirect, or retry.
        status=e.code;e.close();return status,"",b"",False
    except (URLError,TimeoutError,OSError,HTTPException):
        return None,"",b"",False

def select(queue,max_hosts=MAX_HOSTS):
    if type(max_hosts) is not int or not 1<=max_hosts<=MAX_HOSTS:raise ValueError("invalid host bound")
    selected=[];seen=set();skipped=0
    for o in queue["items"]:
        k=(o["provider"].strip().casefold(),o["name"].strip().casefold())
        url=ALLOW.get(k)
        if not url or url not in o["public_sources"]:
            skipped+=1;continue
        host=urlsplit(url).hostname
        if host in seen or len(selected)>=max_hosts:
            skipped+=1;continue
        seen.add(host);selected.append({"provider":o["provider"],"name":o["name"],"public_document":url,"record_sha256":o["record_sha256"]})
    return selected,skipped

def robots_decision(text,url):
    """Restricted, fail-closed REP evaluation for our two literal public paths.

    RFC 9309 matching groups combine and the longest matching path wins.
    Complex path syntax is deliberately not implemented: defer rather than
    speculate on permission. Even malformed/zero pacing directives defer.
    """
    groups=[];agents=[];rules=[]
    for raw in text.splitlines():
        line=raw.partition("#")[0].strip()
        if not line:continue
        name,sep,value=line.partition(":")
        name=name.strip().casefold();value=value.strip()
        if not sep:
            return "unknown"
        if name=="user-agent":
            if not re.fullmatch(r"[A-Za-z_-]+|\*",value):return "unknown"
            if rules:
                groups.append((agents,rules));agents=[];rules=[]
            agents.append(value.casefold())
        elif name in ("allow","disallow","crawl-delay","request-rate"):
            if not agents:return "unknown"
            rules.append((name,value))
        # Other records (e.g. Sitemap) do not terminate a group.
    if agents:groups.append((agents,rules))
    specific=[r for a,r in groups if UA.casefold() in a]
    applicable=specific or [r for a,r in groups if "*" in a]
    if not applicable:return "unknown"
    path=urlsplit(url).path
    if not path or not path.isascii() or "%" in path or urlsplit(url).query:return "unknown"
    matches=[]
    for ruleset in applicable:
        for name,value in ruleset:
            if name in ("crawl-delay","request-rate"):return "pacing"
            if not value:continue
            if not value.startswith("/") or not value.isascii() or any(c in value for c in "*$%") or any(not 33<=ord(c)<=126 for c in value):
                return "unknown"
            if path.startswith(value):matches.append((len(value),name=="allow"))
    if not matches:return "allow"
    # True (Allow) wins equivalent-length ties.
    return "allow" if max(matches)[1] else "deny"

def probe_one(item,transport):
    url=item["public_document"];robots=f"https://{urlsplit(url).hostname}/robots.txt"
    status,ctype,body,truncated=transport(robots,ROBOTS_LIMIT)
    result={**item,"robots_http_status":status,"page_http_status":None,"page_fingerprint":None,"fingerprint_kind":None,"bytes_hashed":0,"availability":"not_verified"}
    if status!=200 or truncated or "text/plain" not in ctype.casefold():
        return {**result,"result":"robots_unavailable_or_unrecognized_no_page_request"}
    try:
        text=body.decode("utf-8-sig",errors="strict")
        if "<html" in text[:1024].casefold() or "<!doctype" in text[:1024].casefold():
            return {**result,"result":"robots_unavailable_or_unrecognized_no_page_request"}
        decision=robots_decision(text,url)
        if decision=="unknown":return {**result,"result":"robots_unavailable_or_unrecognized_no_page_request"}
        if decision=="deny":return {**result,"result":"robots_disallows_no_page_request"}
        if decision=="pacing":return {**result,"result":"robots_pacing_requires_manual_review_no_page_request"}
    except (UnicodeError,ValueError):
        return {**result,"result":"robots_unavailable_or_unrecognized_no_page_request"}
    status,ctype,body,truncated=transport(url,PAGE_LIMIT)
    result["page_http_status"]=status
    if status==200:
        if not body:return {**result,"result":"empty_200_unknown"}
        if "text/html" not in ctype.casefold() and "text/plain" not in ctype.casefold():
            return {**result,"result":"unexpected_content_type_unknown"}
        return {**result,"result":"public_response_received_terms_unverified","fingerprint_kind":"bounded_prefix_sha256" if truncated else "response_body_sha256","page_fingerprint":hashlib.sha256(body).hexdigest(),"bytes_hashed":len(body)}
    return {**result,"result":"page_not_readable_unknown_no_retry"}

def report(base_raw,watch_raw,now,network=False,transport=fetch,max_hosts=MAX_HOSTS):
    q=plan(base_raw,watch_raw,now)
    selected,skipped=select(q,max_hosts)
    rows=[probe_one(x,transport) if network else {**x,"result":"planned_only","availability":"not_verified"} for x in selected]
    return {"executor":"Dot (OpenAI personal AI assistant)","mode":"BOUNDED_PUBLIC_LIVENESS_NOT_TERMS_OR_ACCOUNT_VERIFICATION","as_of":q["as_of"],"catalogue_sha256":q["base_sha256"],"watch_sha256":q["watch_sha256"],"due_count":q["due_count"],"selected_count":len(rows),"skipped_in_returned_queue":skipped,"omitted_by_queue_limit":q["omitted_by_limit"],"network_enabled":network,"items":rows,"note":"At most 2 exact public documentation hosts; robots checked first; no login, cookies, redirects, retry, raw page text, status changes, expiry updates, claims or availability conclusions. Response fingerprints may change for unrelated reasons."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalogue");p.add_argument("--watch",required=True);p.add_argument("--at",required=True);p.add_argument("--network",action="store_true")
    a=p.parse_args()
    try:print(json.dumps(report(Path(a.catalogue).read_bytes(),Path(a.watch).read_bytes(),dt(a.at),a.network),ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:print("ERROR:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
