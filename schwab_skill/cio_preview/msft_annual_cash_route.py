"""Unmounted route adapter. Only a trusted server host can authorize operator."""
from msft_annual_cash_static import assemble,closed,CUTOFF
ROUTE='/api/research-desk/msft-annual-cash'
def handle_msft_annual_cash(*,operator_authorized,query_items):
 if operator_authorized is not True:return {'ok':True,'data':closed('operator_only')}
 if sorted(query_items)!=[('as_of',CUTOFF),('ticker','MSFT')]:return {'ok':True,'data':closed('fixed_scope_required')}
 return {'ok':True,'data':assemble()}
def research_msft_annual_cash(request,*,operator_authorized):
 return handle_msft_annual_cash(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
