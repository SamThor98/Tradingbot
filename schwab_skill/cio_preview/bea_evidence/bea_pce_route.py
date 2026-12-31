"""Unmounted operator-only adapter; trusted operator flag from server context only."""
from .bea_pce_static import assemble,closed
ROUTE_PATH='/api/research-desk/bea-pce-release'
def handle_bea_pce(*,operator_authorized,query_items):
    if operator_authorized is not True: return {'ok':True,'data':closed('operator_only')}
    if query_items: return {'ok':True,'data':closed('unexpected_query_parameter')}
    return {'ok':True,'data':assemble()}
def research_bea_pce(request,*,operator_authorized):
    return handle_bea_pce(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
