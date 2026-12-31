"""Unmounted pure adapter, trusted operator from server guard, no tenant."""
from .fed_g17_static import assemble,closed
ROUTE_PATH='/api/research-desk/fed-g17-table11'
def handle_fed_g17(*,operator_authorized,query_items):
    if operator_authorized is not True: return {'ok':True,'data':closed('operator_only')}
    if query_items: return {'ok':True,'data':closed('unexpected_query_parameter')}
    return {'ok':True,'data':assemble()}
def research_fed_g17(request,*,operator_authorized):
    return handle_fed_g17(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
