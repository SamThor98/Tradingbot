"""Host adapter; audience must come from trusted host auth, not query/body."""
from starlette.responses import Response, JSONResponse
from sector_breadth_static import read_canonical_bytes, CUTOFF
ROUTE_PATH="/api/research-desk/current-sector-breadth"

def current_sector_breadth_get(request, *, audience):
    if audience != "operator":
        return JSONResponse({"status":"unavailable","reason":"tenant_local_reads_forbidden"},status_code=403)
    q=request.query_params
    if set(q.keys())!={"as_of"} or len(q.getlist("as_of"))!=1 or q["as_of"]!=CUTOFF:
        return JSONResponse({"status":"invalid","reason":"fixed_cutoff_required"},status_code=400)
    raw=read_canonical_bytes(audience=audience,as_of=CUTOFF)
    if raw is None:
        return JSONResponse({"status":"unavailable","reason":"sealed_snapshot_unavailable"},status_code=503)
    return Response(raw,media_type="application/json",headers={"Cache-Control":"no-store"})
