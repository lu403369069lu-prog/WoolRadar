#!/usr/bin/env python3
"""Dot: real CLI regression for structured source fields and parser behavior."""
import copy,json,pathlib,subprocess,tempfile
from render_offers import update
root=pathlib.Path(__file__).resolve().parents[1]
data=json.loads((root/'scripts/fixtures/offer-status-20261228.json').read_text())
cases=[]
def mutated(name,fn,code):
    d=copy.deepcopy(data);fn(d);cases.append((name,json.dumps(d).encode(),code))
def raw(name,payload,code):cases.append((name,payload,code))
mutated('real data',lambda d:None,0)
mutated('unverified source cannot be verified',lambda d:d['offers'][4].update(source_type='official_terms'),1)
mutated('future structured evidence',lambda d:d['offers'][4].update(evidence_date='2030-01-01'),1)
mutated('missing structured date',lambda d:d['offers'][4].update(evidence_date=None),1)
mutated('partial metadata',lambda d:d['offers'][0].pop('category'),1)
mutated('unknown category',lambda d:d['offers'][0].update(category='invalid'),1)
mutated('exact deadline wrong date',lambda d:d['offers'][5].update(deadline_at='2027-01-08T16:00:00Z'),1)
mutated('exact deadline invalid time',lambda d:d['offers'][5].update(deadline_at='2027-01-07T24:00:00Z'),1)
mutated('deadline missing source',lambda d:d['offers'][5].update(deadline_source=None),1)
mutated('deadline source only',lambda d:d['offers'][0].update(deadline_source='https://example.com'),1)
mutated('deadline malformed source',lambda d:d['offers'][5].update(deadline_source='https://[bad'),1)
mutated('NUL source',lambda d:d['offers'][0].update(evidence_url='https://example.com/\x00'),1)
mutated('malformed URL',lambda d:d['offers'][0].update(evidence_url='https://[wrong'),1)
mutated('future evidence text',lambda d:d['offers'][4].update(evidence='Verified 2030-01-01'),1)
mutated('float schema',lambda d:d.update(schema_version=1.0),1)
mutated('null offers',lambda d:d.update(offers=None),1)
def unicode_duplicate(d):
 o=copy.deepcopy(d["offers"][0]);o["name"]="Café";d["offers"].append(o)
 q=copy.deepcopy(o);q["name"]="Café";q["evidence_url"]="https://example.com/other";d["offers"].append(q)
mutated('NFC duplicate provider and name',unicode_duplicate,1)
mutated('paired claim fields',lambda d:d['offers'][4].update(claim_route='signup',card_requirement='not_required'),0)
mutated('missing claim card',lambda d:d['offers'][4].update(claim_route='signup'),1)
mutated('bad claim route',lambda d:d['offers'][4].update(claim_route=['signup'],card_requirement='not_required'),1)
mutated('unknown card enum',lambda d:d['offers'][4].update(claim_route='signup',card_requirement='never'),1)
mutated('unverified claim source',lambda d:d['offers'][4].update(claim_route='signup',card_requirement='not_required',source_type='unverified',status='pending'),1)
b=json.dumps(data).encode()
raw('duplicate root',b.replace(b'"schema_version": 1',b'"schema_version":2,"schema_version":1'),2)
raw('escaped duplicate',b.replace(b'"schema_version": 1',b'"schema_version":2,"schema_versio\\u006e":1'),2)
raw('duplicate nested',b.replace(b'"status": "dead"',b'"status":"verified","status":"dead"',1),2)
raw('binary invalid UTF8',b'\xff',2)
raw('root array',b'[]',1)
raw('not JSON',b'{',2)
with tempfile.TemporaryDirectory() as td:
    f=pathlib.Path(td)/'offers.json'
    passed=0
    for name,payload,expected in cases:
        f.write_bytes(payload)
        p=subprocess.run(['python3',str(root/'scripts/validate_offers.py'),str(f),'--today','2026-12-28','--index',str(root/'index.html')],capture_output=True,text=True)
        ok=p.returncode==expected and 'Traceback' not in p.stderr;passed+=ok
        print(('PASS' if ok else 'FAIL'),name,p.returncode,expected)
        if not ok:print(p.stdout,p.stderr)
    # The actual generated catalogue now contains an escaped ampersand.
    # Earlier substring detection falsely warned about the visible fallback
    # while accepting names present only in JSON or a different card's notes.
    actual=copy.deepcopy(data)
    target='Example & MVP developer grant'
    escaped='Example &amp; MVP developer grant'
    actual['offers'][0]['name']=target
    idx=update((root/'index.html').read_text(),actual)
    src=pathlib.Path(td)/'index.html'
    f.write_text(json.dumps(actual))
    real_heading='<h2>'+escaped+' <span class="badge '+('dead' if actual['offers'][0]['status']=='dead' else 'pending')+'">'
    assert real_heading in idx
    drift_cases=[
        ('escaped visible fallback',idx,False,False),
        ('name only in JSON or notes',idx.replace(real_heading,real_heading.replace(escaped,'Missing fallback card'),1),True,False),
        ('prefix is not exact name',idx.replace(real_heading,real_heading.replace(escaped,escaped+' replacement'),1),True,False),
        ('visible date not JSON date',idx.replace('<time id="snapshot-date">'+actual['generated_at']+'</time>','<time id="snapshot-date">2026-12-27</time>',1),False,True),
        ('missing fallback block',idx.replace('<!-- offers-start -->','<!-- not-offers -->',1),False,False),
    ]
    for name,page,missing,date_drift in drift_cases:
        src.write_text(page)
        proc=subprocess.run(['python3',str(root/'scripts/validate_offers.py'),str(f),'--today','2026-12-28','--index',str(src)],capture_output=True,text=True)
        ok=(proc.returncode==0 and ((f"static fallback lacks offer {target!r}" in proc.stdout)==missing) and (('visible generated_at differs' in proc.stdout)==date_drift) and (('missing or ambiguous block' in proc.stdout)==(name=='missing fallback block')))
        passed+=ok
        print(('PASS' if ok else 'FAIL'),name)
        if not ok:print(proc.stdout,proc.stderr)
    total=len(cases)+len(drift_cases)
    print(f'{passed}/{total} structured CLI cases passed')
    raise SystemExit(passed!=total)
