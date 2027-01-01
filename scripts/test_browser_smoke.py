"""Real Chrome regression against isolated public catalogue fixture.
No external browsing, credentials, or browser sandbox changes. The test-only HTML
inserts a deterministic clock before app scripts; offer-status.js stays identical.
"""
import argparse, hashlib, http.server, json, os, pathlib, shutil, socket
import subprocess, tempfile, threading, time, urllib.parse, urllib.request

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
    html = (root / "index.html").read_text(encoding="utf-8")
    assert html.count("<head>") == 1
    return {"index.html": html.replace("<head>", "<head>" + CLOCK_SCRIPT, 1).encode(),
            "offer-status.js": (root / "offer-status.js").read_bytes(),
            "offers.json": (root / "offers.json").read_bytes()}

def serve(files):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = urllib.parse.urlsplit(self.path).path.lstrip("/") or "index.html"
            if name not in files:
                self.send_error(404); return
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
    driver=shutil.which("chromedriver") or str(pathlib.Path(os.environ.get("CHROMEWEBDRIVER","."))/"chromedriver")
    chrome=shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    if not chrome or not pathlib.Path(driver).is_file():
        server.shutdown(); server.server_close()
        raise RuntimeError("Stock Chrome/ChromeDriver not installed")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    url=f"http://127.0.0.1:{server.server_port}/"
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
                def nav(suffix=""):
                    call("POST","/url",{"url":url+suffix})
                    wait_for(lambda: js("return document.querySelector('#source-status')?.textContent.includes('Fetched records')"))
                nav()
                label=call("POST","/element",{"using":"css selector","value":"#filter-q"})[ELEMENT]
                assert call("GET","/element/"+label+"/computedlabel")=="Search text / 搜索文本", "actual accessible name"
                print("PASS actual accessible name",flush=True)
                for mode in ("","value"):
                    nav()
                    result=js("""const f=document.querySelector('#filter-sort');
f.value=%s;f.dispatchEvent(new Event('change'));
const cards=[...document.querySelectorAll('#offers .offer')];
const pick=s=>cards.find(c=>c.querySelector('h2, h3')?.textContent.includes(s));
const epic=pick('Epic Games Store holiday free game'), replit=pick('Holiday two-month Pro offer');
const anchor=epic.querySelector('details a'); anchor.focus();
const before=document.activeElement===anchor;
const old=cards.indexOf(replit);
window.__testClock=Date.parse('2027-01-01T07:59:00Z');window.dispatchEvent(new Event('focus'));
const after=[...document.querySelectorAll('#offers .offer')];
return {before,focused:document.activeElement===anchor,connected:anchor.isConnected,count:after.length,
expired:/Expired/.test(replit.querySelector('.badge').textContent),moved:after.indexOf(replit)>old};""" % json.dumps(mode))
                    print("focus",mode,result,flush=True)
                    assert result==dict(before=True,focused=True,connected=True,count=48,expired=True,moved=True)
                nav("?view=core-unverified&case=omit")
                result=js("""document.querySelector('#prepare-shortlist').click();
const visible=[...document.querySelectorAll('#offers .offer')].filter(c=>!c.hidden).length;
return {visible, count:document.querySelector('#shortlist-count').textContent,
text:document.querySelector('#shortlist-text').value};""")
                print("shortlist visible",result["visible"],"summary",result["count"],flush=True)
                assert result["visible"]==9
                assert "9 of 9 matching record(s) omitted" in result["count"]
                assert "9 of 9 matching record(s) omitted" in result["text"]
                assert not any(line.startswith("1. ") for line in result["text"].splitlines())
                print("PASS all 3 real Chrome candidate behaviors",flush=True)
            finally:
                if session:
                    try:rpc(base,"DELETE","/session/"+session)
                    except Exception:pass
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                server.shutdown();server.server_close()

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("root",type=pathlib.Path);p.add_argument("--fixture-check",action="store_true")
    a=p.parse_args()
    if a.fixture_check:
        files=fixture(a.root)
        assert files["offer-status.js"]==(a.root/"offer-status.js").read_bytes()
        assert files["offers.json"]==(a.root/"offers.json").read_bytes()
        assert files["index.html"].replace(CLOCK_SCRIPT.encode(),b"",1)==(a.root/"index.html").read_bytes()
        s=serve(files)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/offer-status.js",timeout=3) as r:
                assert r.read()==files["offer-status.js"]
                assert r.headers["Content-Security-Policy"]==CSP
            print("PASS fixture-only: exact reversible clock injection, JS and catalogue bytes, local server CSP. Browser unexecuted.")
        finally:s.shutdown();s.server_close()
    else:run(a.root)
