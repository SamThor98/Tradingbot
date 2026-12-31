"""Unmounted diagnostic adapter; trusted operator only, no query accepted."""
from source_clock_quality_static import assemble,closed
ROUTE='/api/research-desk/source-clock-quality'
def handle_source_clock_quality(*,operator_authorized,query_items):
 if operator_authorized is not True:return {'ok':True,'data':closed('operator_only')}
 if query_items:return {'ok':True,'data':closed('unexpected_query_parameter')}
 return {'ok':True,'data':assemble()}
def research_source_clock_quality(request,*,operator_authorized):
 return handle_source_clock_quality(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
