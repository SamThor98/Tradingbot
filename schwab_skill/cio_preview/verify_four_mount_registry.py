
from pathlib import Path
import hashlib,json
from starlette.requests import Request
import test_preview as tp
from dump_parent_49 import prior_urls,route_name
from source_registry_route import research_source_registry
from weekly_stage_route import weekly_stage_get
from sector_breadth_route import current_sector_breadth_get
ROOT=Path(__file__).resolve().parent
PARENT=Path(r"D:\TradingBot_cio_final_registry_complete_20261230")
VOLATILE={"elapsed_ms","elapsed_sec","audited_at","checked_at","last_check","session_clock_now_et"}
def drop(x):
 if isinstance(x,dict):return {k:drop(v) for k,v in x.items() if k not in VOLATILE}
 if isinstance(x,list):return [drop(v) for v in x]
 return x
urls=prior_urls()+["/api/research-desk/ppi-macro?as_of=2026-12-29","/api/research-desk/annual-cash-conversion?as_of=2026-12-29","/api/research-desk/source-registry"]
assert len(urls)==52
m=[];intentional=[]
for url in urls:
 status,body=tp.asgi_json("GET",url);assert status==200 and body.get("ok") is True,url
 old=json.loads((ROOT/"out/parent_live_51"/route_name(url)).read_bytes())
 if url.endswith("/source-registry"):
  assert old["data"]["sources"]==body["data"]["sources"][:14] and old["data"]["existing_catalog_sources"]==body["data"]["existing_catalog_sources"]==16
  assert body["data"]["registered_rows"]==18 and body["data"]["new_products_live_availability_claim"] is False
  intentional.append(url)
 elif drop(body)!=drop(old):m.append(url)
 print("prior",url,"OK" if url not in m else "MISMATCH",flush=True)
assert not m,m
raws={"/api/research-desk/weekly-stage-context?as_of=2026-12-29":("snapshot.json","c86d44effaf94f8808c5b2839f6af2f9acbb0335eb4f285c0ea36168d8cc7794"),"/api/research-desk/current-sector-breadth?as_of=2026-12-29":("out/sector_breadth.json","45a3e9b2fb290ddc233842aa59ed5eeaceeb495ac33b55d6f31e91789e38cea7")}
for url,(rel,sha) in raws.items():
 response=tp.asgi_request("GET",url);assert response["status"]==200 and response["body"]==(ROOT/rel).read_bytes() and hashlib.sha256(response["body"]).hexdigest()==sha
 route=url.split("?")[0]
 for query in ["","?as_of=2026-12-30","?as_of=2026-12-29&as_of=2026-12-29","?as_of=2026-12-29&tenant=true"]:
  assert tp.asgi_request("GET",route+query)["status"]==400
for url,rel in [("/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29","out/cvx_annual_cash.json"),("/api/research-desk/housing-rendered","data/housing_payload.json")]:
 status,body=tp.asgi_json("GET",url);assert status==200 and body["data"]==json.loads((ROOT/rel).read_bytes())
for u in ["/api/research-desk/housing-rendered?x=1","/api/research-desk/housing-rendered?operator_authorized=true","/api/research-desk/source-registry?x=1","/api/research-desk/source-registry?all_four_hosts_verified=true"]:
 assert tp.asgi_json("GET",u)[1]["data"]["authorized"] is False
for u in ["/api/research-desk/cvx-annual-cash?ticker=AAPL&as_of=2026-12-29","/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29&x=1","/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29&ticker=CVX"]:
 assert tp.asgi_json("GET",u)[1]["data"]["status"] in {"invalid","unavailable"}
for u in ["/snapshot.json","/out/sector_breadth.json","/data/housing_payload.json","/data/PUBLIC_RENDERED_RECEIPT.json","/api/tenant/research-desk/weekly-stage-context","/api/tenant/research-desk/current-sector-breadth","/api/tenant/research-desk/cvx-annual-cash","/api/tenant/research-desk/housing-rendered","/api/tenant/research-desk/source-registry"]:
 assert tp.asgi_request("GET",u)["status"]==404,u
for u in [*raws,"/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29","/api/research-desk/housing-rendered","/api/research-desk/source-registry"]:
 assert tp.asgi_request("GET",u,[(b"host",b"evil.com")])["status"]==403
 assert tp.asgi_request("GET",u,[(b"host",b"127.0.0.1:8183"),(b"origin",b"https://evil.com")])["status"]==403
 assert tp.asgi_request("POST",u)["status"]==405
def req(path,q=b""):
 return Request({"type":"http","method":"GET","path":path,"query_string":q,"headers":[]})
assert weekly_stage_get(req("/api/research-desk/weekly-stage-context",b"as_of=2026-12-29"),audience="tenant").status_code==403
assert current_sector_breadth_get(req("/api/research-desk/current-sector-breadth",b"as_of=2026-12-29"),audience="tenant").status_code==403
assert json.loads(research_source_registry(req("/api/research-desk/source-registry"),operator_authorized=False,all_four_hosts_verified=True).body)["data"]["authorized"] is False
assert json.loads(research_source_registry(req("/api/research-desk/source-registry"),operator_authorized=True,all_four_hosts_verified=False).body)["data"]["authorized"] is False
for n in ["preview.css","launch_preview.py"]:assert (ROOT/n).read_bytes()==(PARENT/n).read_bytes()
result={"prior_cases":52,"unchanged":51,"intentional_registry_expansion_preserved_14":intentional,"route_mismatches":m,"volatile_keys":sorted(VOLATILE),"four_mount_routes":"exact payload equality","raw_weekly_sector":"exact bytes","query_auth_tenant_guards":"PASS","launcher_css_unchanged":True,"live_ports_called":False}
path=ROOT/"out/four_mount_registry_verify.json"
with path.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
print("PASS",json.dumps(result))
