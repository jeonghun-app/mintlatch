import copy,json,pathlib,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import mintlatch as m
J='JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN'
R='4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R'
coin={'id':'asset','symbol':'x','platforms':{'solana':J},'detail_platforms':{'solana':{'contract_address':J,'decimal_place':6}}}
rpc={'result':{'context':{'slot':123},'value':{'owner':next(iter(m.PROGRAMS)),'executable':False,'data':{'parsed':{'type':'mint','info':{'isInitialized':True,'decimals':6,'mintAuthority':None,'freezeAuthority':None}}}}}}
def reader(reg=None,chain=None,reverse=None,network=True):
 calls=[]
 def fetch(u,b=None):
  calls.append((u,b)); ok=not (u==m.RPC and not network)
  ob=(rpc if chain is None else chain) if b else (reverse or {}) if '/contract/' in u else (coin if reg is None else reg)
  return dict(ok=ok,data=ob,status=200 if ok else 429,at='test',digest=None)
 return m.Reader(fetch),calls
class Mappings(unittest.TestCase):
 def test_match_does_not_query_reverse(self):
  rd,c=reader();o=m.check('asset',J,rd);self.assertEqual(o['verdict'],'MATCH');self.assertEqual(len(c),2);self.assertEqual(c[-1][1]['params'][1]['commitment'],'finalized')
 def test_conflict_requires_exact_compare_not_a_valid_token(self):
  rd,c=reader(reverse={'id':'other','platforms':{'solana':R}})
  o=m.check('asset',R,rd);self.assertEqual(o['verdict'],'MISMATCH');self.assertEqual(len(c),3)
  self.assertIn('other',[f['value'] for f in o['facts']])
 def test_coin_reference_omits_solana_not_a_fraud_claim(self):
  rd,c=reader(reg={**coin,'platforms':{'':''},'detail_platforms':{}});o=m.check('asset',R,rd);self.assertEqual(o['verdict'],'INCONCLUSIVE');self.assertEqual(len(c),1)
 def test_unavailable_uninitialized_nonmint_and_wrong_owner(self):
  for val in [None,{'data':{}},{'owner':'11111111111111111111111111111111','data':rpc['result']['value']['data'],'executable':False}]:
   c=copy.deepcopy(rpc);c['result']['value']=val;self.assertEqual(m.check('asset',J,reader(chain=c)[0])['verdict'],'INCONCLUSIVE')
  self.assertEqual(m.check('asset',J,reader(network=False)[0])['verdict'],'INCONCLUSIVE')
  c=copy.deepcopy(rpc);c['result']['value']['data']['parsed']['info']['isInitialized']=False;self.assertEqual(m.check('asset',J,reader(chain=c)[0])['verdict'],'INCONCLUSIVE')
 def test_decimals_conflict_not_match(self):
  c=copy.deepcopy(rpc);c['result']['value']['data']['parsed']['info']['decimals']=9
  self.assertEqual(m.check('asset',J,reader(chain=c)[0])['reasonCode'],'DECIMALS_CONFLICT')
 def test_conflicting_reference_no_strong_claim(self):
  c=copy.deepcopy(coin);c['detail_platforms']['solana']['contract_address']=R
  self.assertEqual(m.check('asset',J,reader(reg=c)[0])['verdict'],'INCONCLUSIVE')
 def test_validation_before_network(self):
  for x,y in [('asset','1'),('https://example.com',J),('asset','1'*44)]:
   rd,c=reader()
   with self.assertRaises(ValueError):m.check(x,y,rd)
   self.assertFalse(c)
 def test_cached_reports_resolve_all_sources(self):
  root=pathlib.Path(__file__).resolve().parents[1]
  reports=json.loads((root/'site/data/cases.json').read_text())['cases']
  for c in reports:
   ids={s['id'] for s in c['sources']};self.assertTrue(all(f['sourceId'] in ids for f in c['facts']+c['trace']))
  self.assertEqual([c['verdict'] for c in reports],['MATCH','MISMATCH','INCONCLUSIVE'])
 def test_manifest_change_only(self):
  root=pathlib.Path(__file__).resolve().parents[1];before=set(m.pairs(root/'examples/base.json'));after=m.pairs(root/'examples/proposed.json')
  self.assertEqual(len([x for x in after if x not in before]),2)
