"""Future-only no-query exact operator diagnostic adapter."""
from source_clock_quality12_static import assemble,closed
ROUTE='/api/research-desk/source-clock-quality'
def handle_source_clock_quality12(*,operator_authorized,query_items):
 if operator_authorized is not True:return {'ok':True,'data':closed('operator_only')}
 if not isinstance(query_items,(list,tuple)) or len(query_items)!=0:return {'ok':True,'data':closed('unexpected_query_parameter')}
 return {'ok':True,'data':assemble()}
def research_source_clock_quality12(request,*,operator_authorized):
 return handle_source_clock_quality12(operator_authorized=operator_authorized,query_items=list(request.query_params.multi_items()))
