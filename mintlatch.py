#!/usr/bin/env python3
"""MintLatch: evidence-first triage for Solana token list changes. Python 3.9+, no deps."""
import argparse, datetime as dt, hashlib, json, os, re, sys, time
from pathlib import Path
from urllib import request,error,parse
CG="https://api.coingecko.com/api/v3"
RPC="https://api.mainnet-beta.solana.com"
PARAMS="?localization=false&tickers=false&market_data=false&community_data=false&developer_data=false&sparkline=false"
PROGRAMS={"TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA":"SPL Token","TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb":"Token-2022"}
ABC="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
NOW=lambda:dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
class NoRedirect(request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
OPENER=request.build_opener(NoRedirect())
def validmint(s):
 if not isinstance(s,str) or not 32<=len(s)<=44 or any(c not in ABC for c in s):return False
 n=0
 for c in s:n=n*58+ABC.index(c)
 return len(s)-len(s.lstrip('1'))+(n.bit_length()+7)//8==32
def validid(s):return isinstance(s,str) and bool(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}',s))
def transport(url,body=None):
 hdr={"User-Agent":"MintLatch/1.0 (+Solana token-list review)","Accept":"application/json"}
 if url.startswith(CG+'/') and os.getenv('COINGECKO_DEMO_API_KEY'):hdr['x-cg-demo-api-key']=os.environ['COINGECKO_DEMO_API_KEY']
 if body is not None:hdr['Content-Type']='application/json'
 req=request.Request(url,headers=hdr,data=json.dumps(body).encode() if body is not None else None)
 for i in range(2):
  started=NOW()
  try:
   with OPENER.open(req,timeout=12) as r:
    raw=r.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError('response too large')
    obj=json.loads(raw)
    if not isinstance(obj,dict):raise ValueError('not an object')
    return dict(ok=True,status=r.status,at=started,data=obj,digest=hashlib.sha256(raw).hexdigest())
  except error.HTTPError as e:
   if i==0 and e.code in (502,503,504):time.sleep(1);continue
   return dict(ok=False,status=e.code,at=started,data={},digest=None)
  except (ValueError,OSError) as e:return dict(ok=False,status='unavailable',at=started,data={},digest=None)
class Reader:
 def __init__(self,fetch=transport):self.fetch=fetch;self.memo={}
 def read(self,url,body=None):
  key=(url,json.dumps(body,sort_keys=True))
  if key not in self.memo:self.memo[key]=self.fetch(url,body)
  return self.memo[key]
def check(coin_id,mint,reader=None):
 if not validid(coin_id) or not validmint(mint):raise ValueError('Use an exact CoinGecko ID and a base58 address decoding to 32 bytes.')
 rd=reader or Reader(); facts=[]; sources=[]; trace=[]
 claim={'coinId':coin_id,'mint':mint}
 out=dict(id=coin_id+'-'+mint[:7],title=coin_id,claim=claim,trace=trace,facts=facts,sources=sources)
 def evidence(key,label,url,response,view=None,request_fields=None):
  d=dict(id=key,label=label,url=view or url,at=response['at'],httpStatus=response['status'],responseSha256=response['digest'],endpoint=url)
  if request_fields:d['request']=request_fields
  sources.append(d);return response.get('data') or {}
 def step(tool,status,detail,src):trace.append(dict(tool=tool,status=status,detail=detail,sourceId=src))
 def fact(label,value,src):facts.append(dict(label=label,value=value,sourceId=src))
 def finish(verdict,why,text,actions):
  out.update(verdict=verdict,reasonCode=why,summary=text,actions=actions);return out
 url=CG+'/coins/'+coin_id+PARAMS
 res=rd.read(url);j=evidence('CG','CoinGecko · claimed asset record',url,res)
 if not res['ok'] or j.get('id')!=coin_id or not isinstance(j.get('platforms'),dict):
  step('resolve_asset','unavailable','Could not verify an exact CoinGecko asset record.','CG')
  return finish('INCONCLUSIVE','ASSET_UNVERIFIED','The claimed asset could not be verified. No identity match is asserted.',['Check the CoinGecko ID and retry later.'])
 symbol=str(j.get('symbol') or '').upper();fact('CoinGecko ID',coin_id,'CG');fact('Listed symbol',symbol,'CG')
 canonical=j['platforms'].get('solana'); detail_all=j.get('detail_platforms'); detail=detail_all.get('solana') if isinstance(detail_all,dict) else {}
 if not isinstance(detail,dict):detail={}
 secondary=detail.get('contract_address'); dec=detail.get('decimal_place')
 if canonical and secondary and canonical!=secondary:
  step('resolve_asset','conflict','CoinGecko platform and detailed Solana fields disagree.','CG')
  return finish('INCONCLUSIVE','REGISTRY_CONFLICT','CoinGecko reports conflicting Solana contract fields.',['Review the linked asset record before merging.'])
 if not validmint(canonical):
  step('resolve_asset','absent','CoinGecko lists no usable mint under the Solana platform.','CG')
  fact('Solana mapping','Not listed' if not canonical else 'Invalid registry address','CG')
  return finish('INCONCLUSIVE','NO_SOLANA_MAPPING','The reference does not establish a Solana mint for this asset; a wrapped or bridged asset may have its own listing.',['Leave the mapping pending. Check the exact wrapped asset ID.'])
 fact('Listed Solana mint',canonical,'CG')
 if type(dec) is int:fact('Listed decimals',dec,'CG')
 step('resolve_asset','ok','Resolved the exact coin ID and read its platform-specific mint.','CG')
 mismatch=canonical!=mint
 if mismatch:
  step('compare_mints','conflict','Exact address differs; dispatching a reverse lookup for the proposed mint.','CG')
  url2=CG+'/coins/solana/contract/'+mint+PARAMS; rr=rd.read(url2);other=evidence('REV','CoinGecko · reverse contract lookup',url2,rr)
  reverse_id=other.get('id') if rr['ok'] else None
  if validid(reverse_id) and isinstance(other.get('platforms'),dict) and other['platforms'].get('solana')==mint:
   fact('Proposed mint resolves to',reverse_id,'REV');step('identify_alternative','ok','The proposed mint is explicitly listed on the reverse record.','REV')
  else:step('identify_alternative','unknown','No verifiable alternative identity; the forward mismatch is still evidence.','REV')
 else:step('compare_mints','ok','Exact address match. Verify the on-chain account independently.','CG')
 body={'jsonrpc':'2.0','id':1,'method':'getAccountInfo','params':[mint,{'encoding':'jsonParsed','commitment':'finalized'}]}
 rr=rd.read(RPC,body);obj=evidence('SOL','Solana · finalized account read',RPC,rr,view='https://explorer.solana.com/address/'+mint,request_fields=body)
 r=obj.get('result'); ctx=r.get('context') if isinstance(r,dict) else None;slot=ctx.get('slot') if isinstance(ctx,dict) else None
 reliable=rr['ok'] and 'error' not in obj and type(slot) is int and slot>=0 and 'value' in (r or {})
 value=r.get('value') if reliable else None
 if reliable:fact('Finalized slot',slot,'SOL')
 parsed=(((value.get('data') or {}).get('parsed') or {}) if isinstance(value,dict) and isinstance(value.get('data'),dict) else {})
 if not isinstance(parsed,dict):parsed={}
 info=parsed.get('info');owner=value.get('owner') if isinstance(value,dict) else None
 recognized=isinstance(owner,str) and owner in PROGRAMS and isinstance(value,dict) and value.get('executable') is False
 ismint=recognized and parsed.get('type')=='mint' and isinstance(info,dict) and info.get('isInitialized') is True and type(info.get('decimals')) is int and 0<=info['decimals']<=255
 if ismint:
  fact('On-chain decimals',info['decimals'],'SOL');fact('Token program',PROGRAMS[owner],'SOL')
  for key,label in [('mintAuthority','Mint authority'),('freezeAuthority','Freeze authority')]:
   if key in info:fact(label,('None' if info[key] is None else str(info[key])),'SOL')
  step('read_finalized_mint','ok','Finalized initialized SPL mint; captured program and decimals.','SOL')
 elif not reliable:step('read_finalized_mint','unavailable','RPC did not return a usable finalized observation.','SOL')
 elif value is None:step('read_finalized_mint','missing','No account exists at the captured finalized slot.','SOL')
 else:step('read_finalized_mint','unknown','The account is not a verified supported initialized mint.','SOL')
 if mismatch:return finish('MISMATCH','DIFFERENT_MINT','The proposed address is not the Solana mint listed for '+coin_id+'. A valid on-chain token alone is not an identity match.',['Hold the proposed mapping.','Compare the claimed and reverse-resolved IDs before replacing either field.'])
 if not ismint:return finish('INCONCLUSIVE','MINT_UNVERIFIED','The registry address agrees, but a supported initialized mint could not be independently verified.',['Retry finalized RPC or inspect the account; do not auto-approve.'])
 if type(dec) is not int:return finish('INCONCLUSIVE','DECIMALS_UNLISTED','The address agrees but CoinGecko does not provide integer decimals for cross-checking.',['Inspect the precision and reference before merging.'])
 if dec!=info['decimals']:return finish('MISMATCH','DECIMALS_CONFLICT','The address agrees, but CoinGecko and the mint account disagree on decimals.',['Hold this change until precision is reconciled.'])
 return finish('MATCH','ADDRESS_AND_DECIMALS_AGREE','CoinGecko’s listed Solana address and decimals agree with the finalized initialized mint account.',['Identity checks passed. Assess other listing requirements separately.'])
def human(o):
 print(o['verdict']+' · '+o['claim']['coinId']+' · '+o['reasonCode']);print(o['summary'])
 for x in o['trace']:print('  ['+x['sourceId']+'] '+x['tool']+': '+x['detail'])
 for s in o['sources']:print('  '+s['id']+' '+s['url']+' @ '+s['at'])
 print('Data provided by CoinGecko · https://www.coingecko.com/en/api')
def pairs(path):
 rows=json.loads(Path(path).read_text())
 if not isinstance(rows,dict) or not isinstance(rows.get('tokens'),list):raise ValueError('Expected a token list object with a tokens array.')
 out=[]
 for row in rows['tokens']:
  if not isinstance(row,dict):raise ValueError('Invalid token-list row')
  chain=row.get('chainId')
  if type(chain) is not int or chain<0:raise ValueError('Each row must declare an integer chainId; use 101 for Solana mainnet.')
  if chain!=101:continue
  ext=row.get('extensions') or {};coin=row.get('coinId') or (ext.get('coingeckoId') if isinstance(ext,dict) else None);mint=row.get('address') or row.get('mint')
  if not validid(coin) or not validmint(mint):raise ValueError('A Solana row is missing a valid CoinGecko ID or mint.')
  if (coin,mint) not in out:out.append((coin,mint))
 return out
def main():
 cli=argparse.ArgumentParser(description=__doc__);subs=cli.add_subparsers(dest='cmd',required=True)
 c=subs.add_parser('check');c.add_argument('--coin-id',required=True);c.add_argument('--mint',required=True);c.add_argument('--json',action='store_true')
 a=subs.add_parser('audit');a.add_argument('--manifest',required=True);a.add_argument('--base');a.add_argument('--json',action='store_true')
 for sub in (c,a):sub.add_argument('--brief',action='store_true',help='Rank verified evidence IDs for reviewer display; enable a local model with MINTLATCH_MODEL.')
 q=cli.parse_args();rd=Reader()
 if q.cmd=='check':reports=[check(q.coin_id,q.mint,rd)]
 else:
  existing=set(pairs(q.base)) if q.base else set();todo=[x for x in pairs(q.manifest) if x not in existing]
  if len(todo)>25:raise ValueError('Maximum 25 changed mappings per run; split larger reviews.')
  reports=[check(*x,reader=rd) for x in todo]
 if q.brief:
  from model_brief import rank_evidence
  for o in reports:o['evidenceBrief']=rank_evidence(o)
 if q.json:print(json.dumps(reports[0] if q.cmd=='check' else dict(checked=len(reports),reports=reports),indent=2,ensure_ascii=False))
 else:
  for o in reports:
   human(o)
   if q.brief:print('Reviewer evidence order: '+', '.join(o['evidenceBrief']['evidenceIds'])+' ('+('local model' if o['evidenceBrief']['modelUsed'] else 'deterministic')+')')
  if not reports:print('No new or changed Solana mappings.')
 return 1 if any(o['verdict']=='MISMATCH' for o in reports) else 2 if any(o['verdict']=='INCONCLUSIVE' for o in reports) else 0
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,OSError,KeyError) as e:print(str(e),file=sys.stderr);sys.exit(2)
