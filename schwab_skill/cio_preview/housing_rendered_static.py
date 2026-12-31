"""Static rendered-only Census housing evidence. No external access."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
PINS={
 'PUBLIC_RENDERED_RECEIPT.json':('09dab918232cd0fe141cef50ca57a1f5c5f864fbe057f98482b7937a00be2e77',4418),
 'housing_payload.json':('8d0d3f644b3cece73da39b67fd63cfdc10be4e0c573c0076bc68099d84ed8915',4297),
}
MAX_READ=8192
def closed(reason):
    return {'schema_id':'research_housing_rendered_v1','status':'unavailable','reason':reason,'authorized':False,'research_only':True,'read_only':True,'promotion':False,'alpha_claim':False,'pit_qualified':False,'latest_vintage_verified':False,'rows':[],'abspath_omitted':True}
def not_reparse(p):
    s=p.lstat()
    return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
    if name not in PINS:
        raise ValueError('unrecognized evidence file')
    digest,size=PINS[name]
    if not 0<size<=MAX_READ:
        raise ValueError('bad evidence size')
    path=ROOT/'data'/name
    # Validate every ancestor, no reparse/symlink path.
    if not all(not_reparse(p) for p in [path,*path.parents]):
        raise ValueError('noncanonical evidence')
    if path.resolve()!=path or not path.is_file():
        raise ValueError('noncanonical evidence')
    with path.open('rb') as f:
        raw=f.read(size+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('evidence pin mismatch')
    return raw
def assemble():
    try:
        receipt=json.loads(read_pinned('PUBLIC_RENDERED_RECEIPT.json'))
        data=json.loads(read_pinned('housing_payload.json'))
        if data['rows']!=receipt['rows'] or data['published_changes']!=receipt['published_changes']:
            return closed('receipt_payload_mismatch')
        body={k:v for k,v in data.items() if k!='payload_digest'}
        computed=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
        if data['payload_digest']!=computed:
            return closed('payload_digest_mismatch')
        return data
    except (OSError,ValueError,KeyError,TypeError):
        return closed('evidence_unavailable')
