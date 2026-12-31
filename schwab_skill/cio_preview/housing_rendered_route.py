"""Standalone adapter; no route is auto-mounted.
Host must authenticate the loopback operator using its existing guard and
pass exact True from server-side context only. Never expose this adapter as tenant route.
No auth or query fields are obtained from the caller body or headers here.
"""
from housing_rendered_static import assemble,closed
ROUTE_PATH='/api/research-desk/housing-rendered'
def handle_housing_rendered(*, operator_authorized, query_items):
    if operator_authorized is not True:
        return {'ok':True,'data':closed('operator_only')}
    if query_items:
        return {'ok':True,'data':closed('unexpected_query_parameter')}
    return {'ok':True,'data':assemble()}
def research_housing_rendered(request, *, operator_authorized):
    return handle_housing_rendered(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
