#!/usr/bin/env python3
"""Offline consumer of one WoolRadar public review ZIP + host observation.

Run/job/artifact IDs, status, times, source tree and file blobs must be supplied
from independent host observations, never from the ZIP being accepted.
This command performs no network, execution of ZIP content, extraction, sending
or account operation. Passing is a historical consistency check, not a signed
host attestation, delivery to a person, or verification of actual eligibility.
"""
from __future__ import annotations
import argparse, hashlib, io, json, re, stat, sys, zipfile
from datetime import timedelta
from pathlib import Path
from intake_offers import load
from public_review_receipt import INPUTS, NETWORK, EVENTS, make, canonical, digest
from report_offer_health import dt

MAX_ZIP=1024*1024
MAX_MEMBER=128*1024
MAX_OBSERVATION=128*1024
MAX_SOURCE=4*1024*1024
RECEIPT="public-review-receipt.json"
LIVENESS="public-liveness.json"
MODULES=("public_review_receipt","public_core_review","probe_public_sources","intake_offers","report_offer_health","review_existing_offers","validate_offers","plan_public_reviews","public_candidate_holds")
WORKFLOW=".github/workflows/offers-validation.yml"
EXTRA=tuple("scripts/"+m+".py" for m in MODULES)+(WORKFLOW,)
OBS={"schema_version","repository","observed_at","run","job","artifact","checkout","source_blobs"}
RUN={"id","head_sha","event","attempt","name","status","conclusion"}
JOB={"id","run_id","name","status","conclusion","steps"}
ART={"id","run_id","head_sha","name","size","digest","created_at","expires_at","expired"}
CHECKOUT={"sha","tree","parents","base_sha","as_of"}
STEP={"name","status","conclusion"}
GENERATE="Generate and recheck public review receipt"
UPLOAD="Persist public-only review evidence (not final job success)"
PROBE="Scheduled public-document liveness only (not terms verification)"
VALIDATE="Validate offers.json against index.html"

class Rejected(ValueError):pass
def need(v,code):
    if not v:raise Rejected(code)
def hex40(v):return isinstance(v,str) and re.fullmatch(r"[a-f0-9]{40}",v) is not None
def positive(v):return type(v) is int and 0<v<10**20
def fields(v,keys):return isinstance(v,dict) and set(v)==keys
def sha1_blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()

def observation(raw):
    need(0<len(raw)<=MAX_OBSERVATION,"observation_size")
    x=load(raw)
    need(fields(x,OBS) and type(x["schema_version"]) is int and x["schema_version"]==1,"observation_schema")
    need(isinstance(x["repository"],str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}",x["repository"]),"repository")
    r,j,a,c=x["run"],x["job"],x["artifact"],x["checkout"]
    need(fields(r,RUN) and fields(j,JOB) and fields(a,ART) and fields(c,CHECKOUT),"observation_fields")
    need(positive(r["id"]) and positive(r["attempt"]) and r["attempt"]<=10000 and hex40(r["head_sha"]) and r["event"] in EVENTS and r["name"]=="Offers validation","run_identity")
    need(r["status"]=="completed" and r["conclusion"]=="success","run_not_success")
    need(positive(j["id"]) and type(j["run_id"]) is int and j["run_id"]==r["id"] and j["name"]=="validate","job_identity")
    need(j["status"]=="completed" and j["conclusion"]=="success","job_not_success")
    need(isinstance(j["steps"],list) and 4<=len(j["steps"])<=100 and all(fields(s,STEP) and isinstance(s["name"],str) and s["name"] for s in j["steps"]),"step_schema")
    sm={s["name"]:s for s in j["steps"]}
    need(len(sm)==len(j["steps"]),"duplicate_step")
    required={GENERATE:"success",UPLOAD:"success",VALIDATE:"success",PROBE:"success" if r["event"] in NETWORK else "skipped"}
    need(all(k in sm and sm[k]["status"]=="completed" and sm[k]["conclusion"]==v for k,v in required.items()),"required_step_not_observed")
    need(all(s["status"]=="completed" and s["conclusion"] in ("success","skipped") for s in j["steps"]),"nonterminal_step")
    need(positive(a["id"]) and type(a["run_id"]) is int and a["run_id"]==r["id"] and a["head_sha"]==r["head_sha"] and a["name"]==f'woolradar-public-review-{r["id"]}-{r["attempt"]}',"artifact_identity")
    need(type(a["size"]) is int and 0<a["size"]<=MAX_ZIP and isinstance(a["digest"],str) and re.fullmatch(r"sha256:[a-f0-9]{64}",a["digest"]) and a["expired"] is False,"artifact_digest_or_expiry")
    need(hex40(c["sha"]) and hex40(c["tree"]) and isinstance(c["parents"],list) and len(c["parents"])<=2 and all(hex40(x) for x in c["parents"]),"checkout_identity")
    if r["event"]=="pull_request":
        need(hex40(c["base_sha"]) and c["sha"]!=r["head_sha"] and c["parents"]==[c["base_sha"],r["head_sha"]],"pr_checkout_parents")
    else:
        need(c["base_sha"] is None and c["sha"]==r["head_sha"],"checkout_head_mismatch")
    when,created,expires,observed=map(dt,(c["as_of"],a["created_at"],a["expires_at"],x["observed_at"]))
    need(when<=created<=when+timedelta(minutes=15) and created<=observed<expires,"artifact_time_order")
    need(fields(x["source_blobs"],set(INPUTS+EXTRA)) and all(hex40(v) for v in x["source_blobs"].values()),"source_blob_scope")
    return x,when

def zip_members(raw,event):
    expected={RECEIPT,LIVENESS} if event in NETWORK else {RECEIPT}
    need(0<len(raw)<=MAX_ZIP,"zip_size")
    with zipfile.ZipFile(io.BytesIO(raw),"r") as z:
        inf=z.infolist()
        need(len(inf)==len(expected) and {i.filename for i in inf}==expected,"zip_member_scope")
        out={}
        for i in inf:
            mode=(i.external_attr>>16)&0xffff
            need(i.orig_filename==i.filename and not i.is_dir() and stat.S_IFMT(mode) in (0,stat.S_IFREG) and not i.flag_bits&1 and i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),"zip_member_type")
            need(0<i.file_size<=MAX_MEMBER and 0<i.compress_size<=MAX_ZIP,"zip_member_size")
            with z.open(i,"r") as f:
                data=f.read(MAX_MEMBER+1)
                need(len(data)==i.file_size<=MAX_MEMBER,"zip_member_length")
            out[i.filename]=data
    return out

def verify(root,raw,meta_raw):
    x,when=observation(meta_raw)
    r,a,c=x["run"],x["artifact"],x["checkout"]
    need(len(raw)==a["size"] and "sha256:"+digest(raw)==a["digest"],"zip_digest_mismatch")
    # Read only the exact local public inputs; binding them to independently
    # observed checkout blob IDs is essential. Never read paths from archive.
    for path,want in x["source_blobs"].items():
        f=root/path
        need(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root.resolve()),"source_path")
        need(sha1_blob(bounded(f,MAX_SOURCE))==want,"source_blob_mismatch")
    # Current pinned workflow uses the explicit six-space step-name format.
    # A changed format fails closed rather than mistaking a partial job listing
    # for all required checks. This is intentionally not a generic YAML parser.
    wf=bounded(root/WORKFLOW,MAX_SOURCE).decode("utf-8")
    names=re.findall(r"^      - name: ([^\n]+)$",wf,re.M)
    sm={s["name"]:s for s in x["job"]["steps"]}
    need(len(names)>=4 and len(names)==len(set(names)) and {GENERATE,UPLOAD,VALIDATE,PROBE}<=set(names),"workflow_step_manifest")
    need(all(k in sm and sm[k]["conclusion"]==("skipped" if k==PROBE and r["event"] not in NETWORK else "success") for k in names),"workflow_step_coverage")
    need(all(s["conclusion"]=="success" or s["name"]==PROBE and r["event"] not in NETWORK for s in x["job"]["steps"]),"unexpected_skipped_step")
    for mod in MODULES:
        m=sys.modules.get(mod)
        need(m is not None and getattr(m,"__file__",None) and sha1_blob(bounded(Path(m.__file__),MAX_SOURCE))==x["source_blobs"]["scripts/"+mod+".py"],"verifier_module_mismatch")
    members=zip_members(raw,r["event"])
    actual=load(members[RECEIPT])
    expected=make(root,when,r["event"],c["sha"],c["tree"],str(r["id"]),r["attempt"],members.get(LIVENESS))
    need(canonical(actual)==canonical(expected),"receipt_recompute_mismatch")
    # Detect accidental source mutation during recomputation; this is not OS
    # isolation or malicious same-user tampering protection.
    for path,want in x["source_blobs"].items():
        need(sha1_blob(bounded(root/path,MAX_SOURCE))==want,"source_changed_during_verification")
    result={"schema_version":1,"state":"observed_host_success_and_public_artifact_consistent",
      "repository":x["repository"],"run_id":r["id"],"job_id":x["job"]["id"],"artifact_id":a["id"],"event":r["event"],
      "checkout_sha":c["sha"],"tree_sha":c["tree"],"host_observed_at":x["observed_at"],"artifact_as_of":c["as_of"],
      "archive_sha256":digest(raw),"receipt_sha256":digest(members[RECEIPT]),"observation_sha256":digest(meta_raw),
      "core":actual["core"],"liveness_state":actual["liveness"]["state"],
      "limitations":["Caller must obtain metadata independently from the host; this command cannot authenticate it.",
        "Historical result only; not current availability, model authenticity, eligibility, delivery, complete source coverage, or signed attestation.",
        "No external access or sending and no proof of another platform's permissions."]}
    if r["event"] in NETWORK:result["liveness_coverage"]=actual["liveness"]["coverage"]
    return result

def bounded(path,max_size):
    with path.open("rb") as f:
        b=f.read(max_size+1)
    need(len(b)<=max_size,"input_size")
    return b

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path);p.add_argument("--zip",required=True,type=Path);p.add_argument("--observation",required=True,type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(verify(a.root,bounded(a.zip,MAX_ZIP),bounded(a.observation,MAX_OBSERVATION)),ensure_ascii=False,sort_keys=True,indent=2));return 0
    except Rejected as e:
        print("REJECTED:",str(e),file=sys.stderr);return 1
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError,zipfile.BadZipFile,NotImplementedError,RuntimeError) as e:
        print("REJECTED: invalid or unavailable input",type(e).__name__,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
