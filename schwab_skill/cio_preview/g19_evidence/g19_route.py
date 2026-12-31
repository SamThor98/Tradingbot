"""Unmounted fixed GET adapter; trusted host operator only."""
from .g19_static import assemble,closed
ROUTE_PATH="/api/research-desk/fed-g19-release"
def handle_g19(*,operator_authorized,query_items):
    if operator_authorized is not True:return {"ok":True,"data":closed("operator_only")}
    if query_items:return {"ok":True,"data":closed("unexpected_query_parameter")}
    return {"ok":True,"data":assemble()}
def research_g19(request,*,operator_authorized):
    return handle_g19(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
