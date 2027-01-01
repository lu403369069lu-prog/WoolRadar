"""Real Chrome regression against isolated public catalogue fixture.
No external browsing, credentials, or browser sandbox changes. The test-only HTML
inserts a deterministic clock before app scripts; offer-status.js stays identical.
"""
import argparse, hashlib, http.server, json, os, pathlib, shutil, socket
import subprocess, tempfile, threading, time, urllib.parse, urllib.request
from render_offers import update

CLOCK_SCRIPT = """<script>
(() => { const RealDate = Date;
window.__testClock = Date.parse(location.search.includes('case=omit') ?
  '2027-01-05T00:00:00Z' : '2027-01-01T07:58:55Z');
class TestDate extends RealDate {
  constructor(...args) { super(...(args.length ? args : [window.__testClock])); }
  static now() { return window.__testClock; }
}
window.Date = TestDate;
})();
</script>"""
CSP = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; font-src 'self'; base-uri 'none'; object-src 'none'"
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"

def fixture(root):
    """Unmodified current catalogue, tested with the real clock."""
    return {name: (root / name).read_bytes() for name in ("index.html", "offer-status.js", "offers.json")}

def scenario(root):
    """Independent synthetic historical boundary; never a public offer or export."""
    def offer(name, value, category, deadline=None):
        return dict(provider="Synthetic fixture", name=name, amount="Test-only amount",
                    evidence="Synthetic browser regression record", notes="Not a real offer",
                    evidence_url="https://example.com/fixture", status="pending",
                    source_type="official_terms", source_access="public_source",
                    category=category, evidence_date="2026-12-28",
                    expires_at=deadline[:10] if deadline else None, deadline_at=deadline,
                    deadline_source="https://example.com/fixture" if deadline else None,
                    value_usd=value, value_basis="direct_credit" if value is not None else None)
    data=dict(schema_version=1, generated_at="2026-12-28",
              fail_closed_rule="Test-only synthetic fixture",
              status_legend=dict(dead="Expired",pending="Pending",verified="Verified"),
              offers=[offer("Expiring test",500,"other","2027-01-01T07:59:00Z"),
                      offer("Anchor test",100,"other"),
                      offer("Known model test",300,"model-api"),
                      offer("Unknown model test",None,"model-api")])
    html=update((root/"index.html").read_text(encoding="utf-8"),data,
                applicants={"schema_version":1,"routes":[]},protocols={"schema_version":1,"protocols":[]},
                periods={"schema_version":1,"periods":[]},regions={"schema_version":1,"reviews":[]},
                cores={"schema_version":1,"reviews":[]},holds_html="")
    assert html.count("<head>")==1
    return {"index.html":html.replace("<head>","<head>"+CLOCK_SCRIPT,1).encode(),
            "offer-status.js":(root/"offer-status.js").read_bytes(),
            "offers.json":json.dumps(data).encode()}

def serve(files, response_gate=None):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = urllib.parse.urlsplit(self.path).path.lstrip("/") or "index.html"
            if name not in files:
                self.send_error(404); return
            if name == "offers.json" and response_gate is not None:
                if not response_gate.wait(timeout=30):
                    self.send_error(504); return
            body = files[name]
            self.send_response(200)
            self.send_header("Content-Type", {"index.html":"text/html; charset=utf-8","offer-status.js":"text/javascript; charset=utf-8","offers.json":"application/json"}[name])
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def log_message(self, *_): pass
    server=http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

def delayed_scenario(root, invalid=False):
    """Test-only fetched revision, not a production catalogue or export."""
    files=scenario(root)
    data=json.loads(files["offers.json"])
    if invalid:
        data["offers"].pop()
    else:
        expiring=data["offers"][0]
        expiring["notes"]="Synthetic fetched public note"
        data["offers"].append(dict(expiring, name="New test", value_usd=900,
                                   deadline_at=None, deadline_source=None, expires_at=None))
    return dict(files, **{"offers.json":json.dumps(data).encode()})

def rpc(base, method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request(base+path, data=data, method=method, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as response: result=json.load(response)
    value=result["value"]
    if isinstance(value,dict) and "error" in value: raise RuntimeError(value["error"])
    return value

def wait_for(predicate, timeout=15):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if predicate():return
        time.sleep(.1)
    raise AssertionError("browser condition never reached")

def run(root):
    files=fixture(root)
    server=serve(files)
    scenarios=scenario(root)
    scenario_server=serve(scenarios)
    driver=shutil.which("chromedriver") or str(pathlib.Path(os.environ.get("CHROMEWEBDRIVER","."))/"chromedriver")
    chrome=shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    if not chrome or not pathlib.Path(driver).is_file():
        server.shutdown(); server.server_close()
        scenario_server.shutdown(); scenario_server.server_close()
        raise RuntimeError("Stock Chrome/ChromeDriver not installed")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    url=f"http://127.0.0.1:{server.server_port}/"
    scenario_url=f"http://127.0.0.1:{scenario_server.server_port}/"
    print("browser",subprocess.check_output([chrome,"--version"],text=True).strip(),flush=True)
    print("candidate JS sha256",hashlib.sha256(files["offer-status.js"]).hexdigest(),flush=True)
    with tempfile.TemporaryDirectory(prefix="woolradar-browser-") as temp:
        with open(pathlib.Path(temp)/"driver.log","w+") as log:
            proc=subprocess.Popen([driver,f"--port={port}"],stdout=log,stderr=log)
            session=None
            try:
                def ready():
                    try:return bool(rpc(base,"GET","/status").get("ready"))
                    except (OSError,ValueError):return False
                wait_for(ready)
                v=rpc(base,"POST","/session",{"capabilities":{"alwaysMatch":{"browserName":"chrome","goog:chromeOptions":{"binary":chrome,"args":["--headless=new","--disable-background-networking","--disable-default-apps","--no-first-run","--window-size=1280,900"]}}}})
                session=v["sessionId"]; prefix="/session/"+session
                def call(method,path,payload=None):return rpc(base,method,prefix+path,payload)
                def js(script):return call("POST","/execute/sync",{"script":script,"args":[]})
                def nav(suffix="", synthetic=False):
                    call("POST","/url",{"url":(scenario_url if synthetic else url)+suffix})
                    wait_for(lambda: js("return document.querySelector('#source-status')?.textContent.includes('Fetched records')"))
                nav()
                label=call("POST","/element",{"using":"css selector","value":"#filter-q"})[ELEMENT]
                assert call("GET","/element/"+label+"/computedlabel")=="Search text / 搜索文本", "actual accessible name"
                print("PASS actual accessible name",flush=True)
                size=len(json.loads(files["offers.json"])["offers"])
                assert js("return document.querySelectorAll('#offers .offer').length")==size
                assert js("return document.querySelector('#result-count').textContent").startswith(f"{size} of {size} records")
                print("PASS current catalogue count",size,flush=True)
                for mode in ("","value"):
                    nav(synthetic=True)
                    result=js("""const f=document.querySelector('#filter-sort');
f.value=%s;f.dispatchEvent(new Event('change'));
const cards=[...document.querySelectorAll('#offers .offer')];
const pick=s=>cards.find(c=>c.querySelector('h2, h3')?.textContent.includes(s));
const epic=pick('Anchor test'), replit=pick('Expiring test');
const anchor=epic.querySelector('details a'); anchor.focus();
const before=document.activeElement===anchor;
const old=cards.indexOf(replit);
window.__testClock=Date.parse('2027-01-01T07:59:00Z');window.dispatchEvent(new Event('focus'));
const after=[...document.querySelectorAll('#offers .offer')];
return {before,focused:document.activeElement===anchor,connected:anchor.isConnected,count:after.length,
expired:/Expired/.test(replit.querySelector('.badge').textContent),moved:after.indexOf(replit)>old};""" % json.dumps(mode))
                    print("focus",mode,result,flush=True)
                    assert result==dict(before=True,focused=True,connected=True,count=4,expired=True,moved=True)
                nav("?view=core-unverified&case=omit", synthetic=True)
                result=js("""document.querySelector('#prepare-shortlist').click();
const visible=[...document.querySelectorAll('#offers .offer')].filter(c=>!c.hidden).length;
return {visible, count:document.querySelector('#shortlist-count').textContent,
text:document.querySelector('#shortlist-text').value};""")
                print("shortlist visible",result["visible"],"summary",result["count"],flush=True)
                assert result["visible"]==2
                assert "2 of 2 matching record(s) omitted" in result["count"]
                assert "2 of 2 matching record(s) omitted" in result["text"]
                assert not any(line.startswith("1. ") for line in result["text"].splitlines())
                nav("?view=core-unverified&case=mixed", synthetic=True)
                mixed=js("""document.querySelector('#prepare-shortlist').click();
return {visible:[...document.querySelectorAll('#offers .offer')].filter(c=>!c.hidden).length,
count:document.querySelector('#shortlist-count').textContent,text:document.querySelector('#shortlist-text').value};""")
                print("mixed summary",mixed["count"],flush=True)
                assert mixed["visible"]==2 and "1 of 2 matching record(s) omitted" in mixed["count"]
                assert "1 of 2 matching record(s) omitted" in mixed["text"]
                assert "Known model test" in mixed["text"] and "Unknown model test" not in mixed["text"]
                assert len([line for line in mixed["text"].splitlines() if line.startswith("1. ")])==1
                print("PASS real Chrome: current count, accessible name, focus and ordering, zero and partial export",flush=True)
                # Hold only the JSON response, let the actual page become interactive,
                # and then release a revised or invalid public snapshot.
                for mode,invalid in (("",False),("value",False),("",True)):
                    gate=threading.Event()
                    delayed=serve(delayed_scenario(root,invalid),gate)
                    try:
                        call("POST","/url",{"url":f"http://127.0.0.1:{delayed.server_port}/"})
                        wait_for(lambda: js("return document.querySelector('#source-status')?.textContent.includes('Local historical snapshot')"))
                        before=js("""const filter=document.querySelector('#filter-sort');
filter.value=%s;filter.dispatchEvent(new Event('change'));
const cards=[...document.querySelectorAll('#offers .offer')];
const pick=s=>cards.find(c=>c.querySelector('h2, h3')?.textContent.includes(s));
const anchor=pick('Anchor test'), changed=pick('Expiring test'), other=pick('Known model test');
changed.querySelector('details').open=false;other.querySelector('details').open=false;
const link=anchor.querySelector('details a');link.focus();
window.__delayed={cards,anchor,changed,other,link};
return {focused:document.activeElement===link,count:cards.length};""" % json.dumps(mode))
                        assert before==dict(focused=True,count=4)
                        gate.set()
                        marker="fetch or validation failed" if invalid else "Fetched records"
                        wait_for(lambda:js("return document.querySelector('#source-status').textContent.includes("+json.dumps(marker)+")"))
                        after=js("""const prior=window.__delayed;
const cards=[...document.querySelectorAll('#offers .offer')];
const pick=s=>cards.find(c=>c.querySelector('h2, h3')?.textContent.includes(s));
const changed=pick('Expiring test'), names=cards.map(c=>c.querySelector('h2, h3').firstChild.textContent.trim());
return {count:cards.length,unique:new Set(cards).size,retained:cards.filter(c=>prior.cards.includes(c)).length,
anchorSame:pick('Anchor test')===prior.anchor,focused:document.activeElement===prior.link,
connected:prior.link.isConnected,changedSame:changed===prior.changed,
changedClosed:!changed.querySelector('details').open,otherClosed:!prior.other.querySelector('details').open,
updated:changed.textContent.includes('Synthetic fetched public note'),newItem:!!pick('New test'),names};""")
                        print("delayed fetch",mode,"invalid",invalid,after,flush=True)
                        names=after.pop("names")
                        assert after==dict(count=4 if invalid else 5,unique=4 if invalid else 5,
                            retained=4 if invalid else 3,anchorSame=True,focused=True,connected=True,
                            changedSame=invalid,changedClosed=True,otherClosed=True,
                            updated=not invalid,newItem=not invalid)
                        if mode=="value" and not invalid:assert names[0]=="New test"
                    finally:
                        gate.set();delayed.shutdown();delayed.server_close()
                print("PASS real Chrome: delayed revision, added card, retained focus/disclosure, invalid revision fallback",flush=True)
                # Same semantic target/URL may recover focus after replacement,
                # but a changed URL or filtered-out result must not become a new target.
                for revision in ("same", "changed-url", "hidden", "summary"):
                    files=delayed_scenario(root)
                    fetched=json.loads(files["offers.json"])
                    if revision=="changed-url":
                        fetched["offers"][0]["evidence_url"]="https://example.com/revised"
                    elif revision=="hidden":
                        fetched["offers"][0]["category"]="model-api"
                    files["offers.json"]=json.dumps(fetched).encode()
                    gate=threading.Event()
                    delayed=serve(files,gate)
                    try:
                        call("POST","/url",{"url":f"http://127.0.0.1:{delayed.server_port}/"})
                        wait_for(lambda:js("return document.querySelector('#source-status')?.textContent.includes('Local historical snapshot')"))
                        before=js("""const mode=%s;
const card=[...document.querySelectorAll('#offers .offer')].find(c=>c.querySelector('h2').textContent.includes('Expiring test'));
if(mode==='hidden'){const f=document.querySelector('#filter-category');f.value='other';f.dispatchEvent(new Event('change'));}
const target=card.querySelector(mode==='summary'?'summary':'details a');target.focus();
window.__focusOriginal={card,target,href:target.href||null};
return document.activeElement===target;""" % json.dumps(revision))
                        assert before
                        gate.set()
                        wait_for(lambda:js("return document.querySelector('#source-status').textContent.includes('Fetched records')"))
                        after=js("""const old=window.__focusOriginal;
const card=[...document.querySelectorAll('#offers .offer')].find(c=>c.querySelector('h2').textContent.includes('Expiring test'));
const target=document.activeElement;
return {replaced:card!==old.card,oldGone:!old.target.isConnected,hidden:card.hidden,
sameLink:target===card.querySelector('details a')&&target.href===old.href,
summary:target===card.querySelector('summary'),search:target===document.querySelector('#filter-q')};""")
                        print("changed card focus",revision,after,flush=True)
                        assert after==dict(replaced=True,oldGone=True,hidden=revision=="hidden",
                                           sameLink=revision=="same",summary=revision in ("changed-url","summary"),search=revision=="hidden")
                    finally:
                        gate.set();delayed.shutdown();delayed.server_close()
                print("PASS real Chrome: changed card focus restored only to equivalent control, neutral fallback otherwise",flush=True)


            finally:
                if session:
                    try:rpc(base,"DELETE","/session/"+session)
                    except Exception:pass
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                server.shutdown();server.server_close()
                scenario_server.shutdown();scenario_server.server_close()

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("root",type=pathlib.Path);p.add_argument("--fixture-check",action="store_true")
    a=p.parse_args()
    if a.fixture_check:
        files=fixture(a.root)
        assert files["offer-status.js"]==(a.root/"offer-status.js").read_bytes()
        assert files["offers.json"]==(a.root/"offers.json").read_bytes()
        assert files["index.html"]==(a.root/"index.html").read_bytes()
        test=scenario(a.root)
        assert test["offer-status.js"]==files["offer-status.js"]
        assert len(json.loads(test["offers.json"])["offers"])==4
        assert CLOCK_SCRIPT.encode() in test["index.html"]
        assert all(o["provider"]=="Synthetic fixture" for o in json.loads(test["offers.json"])["offers"])
        delayed=delayed_scenario(a.root)
        assert delayed["index.html"]==test["index.html"] and delayed["offer-status.js"]==test["offer-status.js"]
        assert len(json.loads(delayed["offers.json"])["offers"])==5
        assert len(json.loads(delayed_scenario(a.root,True)["offers.json"])["offers"])==3
        s=serve(files)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/offer-status.js",timeout=3) as r:
                assert r.read()==files["offer-status.js"]
                assert r.headers["Content-Security-Policy"]==CSP
            print("PASS fixture-only: unchanged live catalogue and JS, independent synthetic scenario, local server CSP. Browser unexecuted.")
        finally:s.shutdown();s.server_close()
    else:run(a.root)
