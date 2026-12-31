"""Unmounted pure GDP adapter. Trusted operator from host guard, no tenant."""
from bea_gdp_static import assemble,closed
ROUTE_PATH='/api/research-desk/bea-gdp-release'
def handle_bea_gdp(*,operator_authorized,query_items):
    if operator_authorized is not True:return {'ok':True,'data':closed('operator_only')}
    if query_items:return {'ok':True,'data':closed('unexpected_query_parameter')}
    return {'ok':True,'data':assemble()}
def research_bea_gdp(request,*,operator_authorized):
    return handle_bea_gdp(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
