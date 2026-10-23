"""Windows real HTTPS + real sample + negative authorization, no mock endpoints."""
import hashlib
import json
import secrets
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import agent
import crm_parser

state=Path('.local/p4-cloud-20261023')
state.mkdir(exist_ok=True,parents=True)
mode=sys.argv[1]
tenants=json.loads(Path('.local/p2-cloud-20261023/registration.json').read_text())
if mode=='prepare':
    assert not (state/'p4-registration.json').exists()
    rows=[]
    for name in ('brand','tenant','store','wrongbrand','noaction','outsider','revoked','expired'):
        token=secrets.token_urlsafe(48)
        agent.save_token(state/(name+'.dpapi'),token)
        scope='tenant' if name in ('tenant','outsider') else 'store' if name=='store' else 'brand'
        rows.append({'name':name,'user_id':str(uuid.uuid4()),'tenant_id':tenants[1 if name=='outsider' else 0]['tenant_id'],
                     'token_hash':hashlib.sha256(token.encode()).hexdigest(),'scope':scope,
                     'action':'metric.read' if name=='noaction' else 'data.query',
                     'brand_id':None if scope=='tenant' else '888881' if name=='wrongbrand' else '1356675',
                     'store_id':'synthetic-permission-scope-not-business-data' if scope=='store' else None})
    (state/'p4-registration.json').write_text(json.dumps(rows))
    print('Eight isolated test session hashes prepared; credentials DPAPI-protected')
    raise SystemExit(0)
tokens={r['name']:agent.read_token(state/(r['name']+'.dpapi')) for r in json.loads((state/'p4-registration.json').read_text())}
body={'brand_id':'1356675','date_from':'2026-07-15','date_to':'2026-10-13','metrics':crm_parser.HEADERS[3:]}
with httpx.Client(base_url='https://115.29.232.180',verify=True,trust_env=False,timeout=30) as client:
    def query(name='brand',tenant=None,payload=None):
        return client.post('/v1/bi/tenants/'+(tenant or tenants[0]['tenant_id'])+'/crm-brand-day/query',
                           json=payload or body,headers={'Cookie':'__Host-bi_v4_test='+tokens[name]})
    if mode=='revoked':
        assert query().status_code==401
        print('Previously successful P4 session denied after server revocation: PASS')
        raise SystemExit(0)
    first=query()
    assert first.status_code==200,first.text
    data=first.json()
    sample=Path('D:/HuaweiMoveData/Users/HUAWEI/Desktop/自动采集-20261013-110248-打杂陈.xlsx').read_bytes()
    assert hashlib.sha256(sample).hexdigest()==agent.ISOLATED_SAMPLE
    expected=crm_parser.parse(sample,'1356675','打杂陈')
    assert len(data['rows'])==90 and data['missing_days']==0 and data['test_only'] and data['freshness']=='stale'
    for a,b in zip(data['rows'],expected):
        assert a['day']==b['day']
        assert {k:Decimal(v) for k,v in a['values'].items()}==json.loads(b['metrics'],parse_float=Decimal)
    assert first.headers['cache-control']=='no-store, private'
    assert query('tenant').json()==data
    for name in ('store','wrongbrand','noaction','outsider'):
        assert query(name).status_code==403,name
    for name in ('revoked','expired'):
        assert query(name).status_code==401,name
    assert query(tenant=tenants[1]['tenant_id']).status_code==403
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes=list(pool.map(lambda name:query(name).status_code,['brand','outsider','tenant','store']*2))
    assert codes==[200,403,200,403]*2
    assert query(payload={**body,'store_ids':['synthetic-store']}).status_code==422
    assert query(payload={**body,'sql':'select * from ingest.crm_current'}).status_code==422
    assert query(payload={**body,'date_to':'2027-10-13'}).status_code==422
    collector=agent.read_token(Path('.local/p2-cloud-20261023/token-0.dpapi'))
    path='/v1/bi/tenants/'+tenants[0]['tenant_id']+'/crm-brand-day/query'
    assert client.post(path,json=body,headers={'Authorization':'Bearer '+collector}).status_code==401
    assert client.post(path,json=body).status_code==401
    assert client.get('/v1/bi/exports/'+str(uuid.uuid4())).status_code==404
    print(json.dumps({'strict_https':True,'source_rows':90,'numeric_cells_equal':1980,'tenant_brand_rbac_store_denials':True,
                      'revoked_expired_denials':True,'concurrent_tenant_isolation':True,'collector_token_denied':True,
                      'arbitrary_sql_range_store_filters_denied':True,'no_store_cache':True,'publication':'isolated_only'}))
