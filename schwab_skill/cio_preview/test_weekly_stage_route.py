from starlette.requests import Request
from weekly_stage_route import weekly_stage_get
from weekly_stage_static import SHA,SIZE
import hashlib
def request(query):
    return Request({"type":"http","method":"GET","path":"/api/research-desk/weekly-stage-context","query_string":query,"headers":[]})
r=weekly_stage_get(request(b"as_of=2026-12-29"),audience="operator")
assert r.status_code==200 and len(r.body)==SIZE and hashlib.sha256(r.body).hexdigest()==SHA
assert weekly_stage_get(request(b"as_of=2026-12-29"),audience="tenant").status_code==403
for q in (b"",b"as_of=2026-12-30",b"as_of=2026-12-29&as_of=2026-12-29",b"as_of=2026-12-29&path=evil"):
    assert weekly_stage_get(request(q),audience="operator").status_code==400
print("PASS offline request-object exact body and fixed cutoff, tenant and duplicate/arbitrary query rejection")
