"""Unmounted fixed GET adapter; operator truth from trusted host only."""
from .eci_static import assemble,closed
ROUTE_PATH="/api/research-desk/bls-eci-table-a"
def handle_eci(*,operator_authorized,query_items):
    if operator_authorized is not True:return {"ok":True,"data":closed("operator_only")}
    if query_items:return {"ok":True,"data":closed("unexpected_query_parameter")}
    return {"ok":True,"data":assemble()}
def research_eci(request,*,operator_authorized):
    return handle_eci(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
