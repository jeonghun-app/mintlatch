"""Keep only fields used for the identity decision. Replay verifies the decision without a network call."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from mintlatch import Reader,check,RPC,CG
def canonical(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()
def sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def minimal(url,data):
 if url!=RPC:
  out={k:data[k] for k in ('id','symbol') if k in data}
  for k in ('platforms','detail_platforms'):
   obj=data.get(k)
   if isinstance(obj,dict):
    out[k]={}
    if 'solana' in obj:
     if k=='platforms':out[k]['solana']=obj['solana']
     elif isinstance(obj['solana'],dict):out[k]['solana']={z:obj['solana'][z] for z in ('contract_address','decimal_place') if z in obj['solana']}
  return out
 if 'error' in data:return {'error':{'code':(data.get('error') or {}).get('code')}}
 result=data.get('result')
 if not isinstance(result,dict):return {}
 out={'context':{'slot':(result.get('context') or {}).get('slot')}}
 if 'value' in result:
  v=result['value'];out['value']=None
  if isinstance(v,dict):
   dd=v.get('data');parsed=(dd.get('parsed') if isinstance(dd,dict) else None) or {}
   if not isinstance(parsed,dict):parsed={}
   info=parsed.get('info') if isinstance(parsed.get('info'),dict) else {}
   out['value']={'owner':v.get('owner'),'executable':v.get('executable'),'data':{'parsed':{'type':parsed.get('type'),'info':{k:info[k] for k in ('isInitialized','decimals','mintAuthority','freezeAuthority') if k in info}}}}
 return {'result':out}
def build_ledger(reader):
 rows=[]
 for (url,k),r in reader.memo.items():
  data=minimal(url,r['data']); rows.append(dict(endpoint=url,body=json.loads(k),at=r['at'],status=r['status'],ok=r['ok'],rawSha256=r['digest'],projection=data,projectionSha256=sha(data)))
 return {'schema':1,'description':'Normalized decision inputs, not entire API payloads. Full response digest at capture and deterministic digest of the included projection are separate. Hashes are not signatures. Data provided by CoinGecko.', 'responses':rows}
def replay(cases,ledger):
 if ledger.get('schema')!=1 or not cases or not ledger.get('responses'):raise ValueError('Missing cases, evidence, or supported schema')
 rows={};used=set()
 for x in ledger['responses']:
  if x['projectionSha256']!=sha(x['projection']):raise ValueError('Projection digest mismatch')
  key=(x['endpoint'],canonical(x['body']))
  if key in rows:raise ValueError('Duplicate captured request')
  rows[key]=dict(data=x['projection'],digest=x['rawSha256'],at=x['at'],status=x['status'],ok=x['ok'])
 def lookup(url,body=None):
  key=url,canonical(body)
  if key not in rows:raise ValueError('Uncaptured tool call: '+url)
  used.add(key);return rows[key]
 for c in cases:
  out=check(c['claim']['coinId'],c['claim']['mint'],Reader(lookup))
  for k in ['claim','verdict','reasonCode','summary','actions','trace','facts','sources']:
   if out[k]!=c[k]:raise ValueError('Replay mismatch in '+c['id']+': '+k)
 if used!=set(rows):raise ValueError('Unexpected unused evidence')
 return len(cases)
if __name__=='__main__':
 p=root/'site/data'
 print('Verified',replay(json.loads((p/'cases.json').read_text())['cases'],json.loads((p/'evidence.json').read_text())),'case decisions against recorded inputs; no network used.')
