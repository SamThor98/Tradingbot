"""Host adapter: audience derives exclusively from trusted host auth."""
from starlette.responses import Response, JSONResponse
from treasury_curve_static import read_curve,CUTOFF
ROUTE_PATH="/api/research-desk/treasury-curve"
def treasury_curve_get(request, *, audience):
    if audience!="operator" or request.client is None or request.client.host not in {"127.0.0.1","::1"}:
        return JSONResponse({"status":"unavailable","reason":"operator_only"},status_code=403)
    if request.method!="GET": return JSONResponse({"status":"invalid"},status_code=405)
    q=request.query_params
    if set(q.keys())!={"as_of"} or len(q.getlist("as_of"))!=1 or q["as_of"]!=CUTOFF:
        return JSONResponse({"status":"invalid","reason":"fixed_cutoff_required"},status_code=400)
    b=read_curve(audience="operator",as_of=CUTOFF)
    if b is None: return JSONResponse({"status":"unavailable","reason":"sealed_snapshot_unavailable"},status_code=503)
    return Response(b,media_type="application/json",headers={"Cache-Control":"no-store"})
