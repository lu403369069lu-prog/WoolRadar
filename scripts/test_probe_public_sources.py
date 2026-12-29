import copy,hashlib,json,pathlib,subprocess,sys,tempfile,unittest
from unittest.mock import patch
from urllib.error import HTTPError
from probe_public_sources import report,select,fetch,ROBOTS_LIMIT,PAGE_LIMIT,ALLOW,UA
from plan_public_reviews import plan
from report_offer_health import dt
ROOT=pathlib.Path(__file__).resolve().parents[1]
# Pin a minimal subset of public-only records, built from existing public fixture/active
# catalogue, then later tests can use captured source fixtures, never account data.
BASE=(ROOT/'scripts/fixtures/applicant-route-20261228.json').read_bytes()
DATA=json.loads(BASE)['catalogue']
DATA['offers']=[x for x in DATA['offers'] if x['provider']=='Replit' or x['provider']=='Devin']
B=json.dumps(DATA).encode()
WATCH=json.dumps({'schema_version':1,'watch':[]}).encode()
AT=dt('2026-12-28T04:46:00Z')
ALLOW_ROBOTS=(200,'text/plain',b'User-agent: *\nDisallow:\n',False)
def ftransport(responses):
 calls=[]
 def get(url,limit):
  calls.append((url,limit))
  if not responses:raise AssertionError('unexpected network call')
  return responses.pop(0)
 return get,calls
def run(responses,network=True,max_hosts=2):
 get,calls=ftransport(list(responses));r=report(B,WATCH,AT,network,get,max_hosts=max_hosts);return r,calls
class TestProbe(unittest.TestCase):
 def test_dry_run_never_transport(self):
  r,c=run([],False);self.assertEqual(c,[]);self.assertEqual(r['selected_count'],2);self.assertTrue(all(x['availability']=='not_verified' for x in r['items']))
 def test_actual_known_exact_urls_only(self):
  r,c=run([],False);self.assertEqual({x['public_document'] for x in r['items']},set(ALLOW.values()))
 def test_robot_allow_and_body_hash(self):
  r,c=run([ALLOW_ROBOTS,(200,'text/html',b'<html>PUBLIC TEXT</html>',False)],max_hosts=1)
  x=r['items'][0];self.assertEqual(x['page_http_status'],200);self.assertEqual(x['page_fingerprint'],hashlib.sha256(b'<html>PUBLIC TEXT</html>').hexdigest());self.assertEqual(x['availability'],'not_verified');self.assertEqual(len(c),2);self.assertNotIn('PUBLIC TEXT',json.dumps(r))
 def test_robot_disallow_no_page_request(self):
  r,c=run([(200,'text/plain',b'User-agent: *\nDisallow: /',False)],max_hosts=1)
  self.assertEqual(len(c),1);self.assertEqual(r['items'][0]['result'],'robots_disallows_no_page_request')
 def test_robots_404_403_429_or_redirect_never_page(self):
  for code in (404,403,429,302,None):
   r,c=run([(code,'',b'',False)],max_hosts=1);self.assertEqual(len(c),1);self.assertIsNone(r['items'][0]['page_http_status'])
 def test_unknown_robots_plain_html_and_prefix_never_page(self):
  for response in [(200,'text/plain',b'Access denied',False),(200,'text/plain',b'<!doctype html>',False),(200,'text/html',b'User-agent: *\nDisallow:',False),(200,'text/plain',b'User-agent: *\nDisallow:',True)]:
   r,c=run([response],max_hosts=1);self.assertEqual(len(c),1);self.assertEqual(r['items'][0]['availability'],'not_verified')
 def test_robots_pacing_skips(self):
  r,c=run([(200,'text/plain',b'User-agent: *\nCrawl-delay: 10\nDisallow:',False)],max_hosts=1)
  self.assertEqual(len(c),1);self.assertIn('pacing',r['items'][0]['result'])
 def test_longest_disallow_after_broad_allow(self):
  r,c=run([(200,'text/plain',b'User-agent: *\nAllow: /\nDisallow: /holiday-promo-2026\nDisallow: /admin/billing',False)],max_hosts=1)
  self.assertEqual(len(c),1);self.assertEqual(r['items'][0]['result'],'robots_disallows_no_page_request')
 def test_longest_allow_after_broad_disallow(self):
  r,c=run([(200,'text/plain',b'User-agent: *\nDisallow: /\nAllow: /holiday-promo-2026\nAllow: /admin/billing/chatgpt',False),(200,'text/html',b'yes',False)],max_hosts=1)
  self.assertEqual(len(c),2);self.assertEqual(r['items'][0]['page_http_status'],200)
 def test_repeated_matching_groups_combined(self):
  body=f'User-agent: {UA}\nAllow: /\n\nUser-agent: {UA.lower()}\nDisallow: /holiday-promo-2026\nDisallow: /admin/billing'.encode()
  r,c=run([(200,'text/plain',body,False)],max_hosts=1);self.assertEqual(len(c),1);self.assertEqual(r['items'][0]['result'],'robots_disallows_no_page_request')
 def test_specific_group_not_wildcard(self):
  body=f'User-agent: *\nDisallow: /\n\nUser-agent: {UA}\nAllow: /'.encode()
  r,c=run([(200,'text/plain',body,False),(200,'text/html',b'yes',False)],max_hosts=1);self.assertEqual(len(c),2)
 def test_matching_equal_length_allow(self):
  body=b'User-agent: *\nDisallow: /\nAllow: /'
  r,c=run([(200,'text/plain',body,False),(200,'text/html',b'yes',False)],max_hosts=1);self.assertEqual(len(c),2)
 def test_complex_patterns_fail_closed(self):
  for pattern in (b'/*promo*',b'/holiday-promo-2026$',b'/%68oliday-promo-2026',b'/path with space',b'/\xc3\xa9'):
   with self.subTest(pattern=pattern):
    r,c=run([(200,'text/plain',b'User-agent: *\nDisallow: '+pattern,False)],max_hosts=1)
    self.assertEqual(len(c),1);self.assertEqual(r['items'][0]['result'],'robots_unavailable_or_unrecognized_no_page_request')
 def test_all_pacing_values_defer(self):
  for line in (b'Crawl-delay: 0.5',b'Crawl-delay: 0',b'Request-rate: invalid',b'Request-rate:'):
   with self.subTest(line=line):
    r,c=run([(200,'text/plain',b'User-agent: *\n'+line+b'\nAllow: /',False)],max_hosts=1)
    self.assertEqual(len(c),1);self.assertIn('pacing',r['items'][0]['result'])
 def test_no_applicable_group_does_not_probe(self):
  r,c=run([(200,'text/plain',b'User-agent: OtherBot\nAllow: /',False)],max_hosts=1);self.assertEqual(len(c),1)
 def test_sitemap_does_not_split_group(self):
  body=b'User-agent: *\nSitemap: https://example.org/sitemap.xml\nDisallow: /'
  r,c=run([(200,'text/plain',body,False)],max_hosts=1);self.assertEqual(len(c),1)
 def test_malformed_or_orphan_directive_never_probes(self):
  for body in (b'Disallow: /\nUser-agent: *\nAllow: /',b'User-agent: *\nAllow: /\nDisallow /'):
   r,c=run([(200,'text/plain',body,False)],max_hosts=1);self.assertEqual(len(c),1)
 def test_page_denial_or_redirect_no_retry(self):
  for code in (403,429,302,503,None):
   r,c=run([ALLOW_ROBOTS,(code,'',b'',False)],max_hosts=1);self.assertEqual(len(c),2);self.assertIsNone(r['items'][0]['page_fingerprint']);self.assertEqual(r['items'][0]['availability'],'not_verified')
 def test_bounded_prefix_not_complete_body(self):
  r,c=run([ALLOW_ROBOTS,(200,'text/html',b'x'*PAGE_LIMIT,True)],max_hosts=1);o=r['items'][0];self.assertEqual(o['fingerprint_kind'],'bounded_prefix_sha256');self.assertEqual(o['bytes_hashed'],PAGE_LIMIT);self.assertEqual(c[0][1],ROBOTS_LIMIT);self.assertEqual(c[1][1],PAGE_LIMIT)
 def test_no_unexpected_content_or_empty_fingerprint(self):
  for response in [(200,'application/octet-stream',b'ab',False),(200,'text/html',b'',False)]:
   r,c=run([ALLOW_ROBOTS,response],max_hosts=1);self.assertIsNone(r['items'][0]['page_fingerprint'])
 def test_allowlist_changed_source_rejected(self):
  q=plan(B,WATCH,AT);q['items'][0]['public_sources']=['https://replit.com/other']
  selected,skipped=select(q);self.assertEqual(len(selected),1);self.assertEqual(skipped,1)
 def test_bound_and_no_arbitrary_or_login_urls(self):
  with self.assertRaises(ValueError):run([],False,max_hosts=3)
  for url in ['http://replit.com/holiday-promo-2026','https://app.devin.ai/chatgpt','https://replit.com.evil.test/holiday-promo-2026','https://replit.com/holiday-promo-2026?secret=x']:
   with self.assertRaises(ValueError):fetch(url,PAGE_LIMIT)
 def test_transport_bounded_get_has_no_auth_or_cookie(self):
  class Response:
   status=200;headers={"Content-Type":"text/plain"}
   def __init__(self):self.remaining=PAGE_LIMIT+20;self.requests=[]
   def __enter__(self):return self
   def __exit__(self,*args):return False
   def read1(self,n):
    self.requests.append(n);got=min(n,self.remaining);self.remaining-=got;return b"x"*got
  response=Response()
  class Opener:
   def open(self,req,timeout):
    self.req=req;self.timeout=timeout;return response
  op=Opener()
  with patch("probe_public_sources.build_opener",return_value=op):
   status,ctype,body,truncated=fetch(next(iter(ALLOW.values())),PAGE_LIMIT)
  self.assertEqual(op.req.get_method(),"GET");self.assertIsNone(op.req.get_header("Authorization"));self.assertIsNone(op.req.get_header("Cookie"))
  self.assertEqual(len(body),PAGE_LIMIT);self.assertTrue(truncated);self.assertLessEqual(max(response.requests),8192)
  self.assertEqual(sum(response.requests),PAGE_LIMIT+1)
 def test_transport_redirect_handler_and_no_body_on_denial(self):
  class Opener:
   calls=0
   def open(self,req,timeout):self.calls+=1;raise HTTPError(req.full_url,302,"redirect",{},None)
  op=Opener()
  with patch("probe_public_sources.build_opener",return_value=op) as mocked:
   self.assertEqual(fetch(next(iter(ALLOW.values())),PAGE_LIMIT),(302,"",b"",False))
  handler=mocked.call_args.args[0];self.assertIsNone(handler.redirect_request(None,None,None,None,None,None));self.assertEqual(op.calls,1)
 def test_cli_readonly_plan(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=pathlib.Path(tmp)/'base';watch=pathlib.Path(tmp)/'watch';base.write_bytes(B);watch.write_bytes(WATCH)
   q=subprocess.run([sys.executable,str(ROOT/'scripts/probe_public_sources.py'),str(base),'--watch',str(watch),'--at',AT.isoformat()],capture_output=True)
   self.assertEqual(q.returncode,0,q.stderr);self.assertFalse(json.loads(q.stdout)['network_enabled']);self.assertEqual(base.read_bytes(),B);self.assertEqual(watch.read_bytes(),WATCH)
if __name__=='__main__':unittest.main(verbosity=2)
