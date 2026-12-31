"""Read-only adapter for host-authorized GET; the host must derive audience."""
from starlette.responses import Response, JSONResponse
from weekly_stage_static import read_weekly_stage
ROUTE_PATH="/api/research-desk/weekly-stage-context"
def weekly_stage_get(request, *, audience):
    # Caller-provided query cannot confer authority; no tenant artifact reads.
    if audience!="operator":
        return JSONResponse({"status":"unavailable","reason":"tenant_local_reads_forbidden"},status_code=403)
    q=request.query_params
    if set(q.keys())!={"as_of"} or len(q.getlist("as_of"))!=1 or q["as_of"]!="2026-12-29":
        return JSONResponse({"status":"invalid","reason":"fixed_cutoff_required"},status_code=400)
    payload=read_weekly_stage(audience=audience,as_of=q["as_of"])
    if payload is None:
        return JSONResponse({"status":"unavailable","reason":"sealed_snapshot_unavailable"},status_code=503)
    return Response(payload,media_type="application/json",headers={"Cache-Control":"no-store"})
