"""Host-scoped staged registry replacement only after four foundation, five prior, and three new mounts verified."""
from starlette.responses import JSONResponse
from source_registry_static import load_canonical_payload,closed
ROUTE_PATH="/api/research-desk/source-registry"

def research_source_registry(request, *, operator_authorized=False, all_four_hosts_verified=False, all_five_hosts_verified=False, all_three_hosts_verified=False):
    def answer(data):return JSONResponse({"ok":True,"data":data})
    if operator_authorized is not True:
        return answer(closed("operator_authorization_required"))
    if list(request.query_params.multi_items()):
        return answer(closed("unexpected_query_parameter"))
    if all_four_hosts_verified is not True:
        return answer(closed("four_staged_mounts_not_verified"))
    if all_five_hosts_verified is not True:
        return answer(closed("five_staged_mounts_not_verified"))
    if all_three_hosts_verified is not True:
        return answer(closed("three_staged_mounts_not_verified"))
    payload=load_canonical_payload(operator_authorized=True,all_four_hosts_verified=True,all_five_hosts_verified=True,all_three_hosts_verified=True)
    return answer(payload if payload is not None else closed("unavailable"))
