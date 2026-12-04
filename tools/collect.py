from pathlib import Path
import json,sys
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from mintlatch import check,Reader,NOW
from proof import build_ledger,replay
jup='JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN'
ray='4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R'
cases=[('jup-match','Jupiter · exact match','jupiter-exchange-solana',jup),('swapped-mint','Jupiter claim · Raydium address','jupiter-exchange-solana',ray),('native-btc','Bitcoin · no listed Solana mint','bitcoin',ray)]
rd=Reader();reports=[]
for cid,title,coin,mint in cases:
 r=check(coin,mint,rd);r.update(id=cid,title=title,inputKind='reference example' if cid=='jup-match' else 'intentionally constructed test input');reports.append(r);print(cid,r['verdict'],[s['httpStatus'] for s in r['sources']],flush=True)
if [r['reasonCode'] for r in reports]!=['ADDRESS_AND_DECIMALS_AGREE','DIFFERENT_MINT','NO_SOLANA_MAPPING'] or not all(s['httpStatus']==200 for r in reports for s in r['sources']):
 raise SystemExit('Incomplete new capture. Existing public evidence was kept; retry after provider cooldown.')
ledger=build_ledger(rd)
replay(reports,ledger)
(root/'site/data/evidence.json').write_text(json.dumps(ledger,indent=2,ensure_ascii=False)+'\n')
p=root/'site/data/cases.json';p.write_text(json.dumps(dict(capturedAt=NOW(),cases=reports),indent=2,ensure_ascii=False)+'\n')
for name,rows in [('base',[cases[0]]),('proposed',cases)]:
 (root/'examples'/(name+'.json')).write_text(json.dumps({'tokens':[{'chainId':101,'address':m,'extensions':{'coingeckoId':c}} for _,_,c,m in rows]},indent=2)+'\n')
