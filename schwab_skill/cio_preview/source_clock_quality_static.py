"""Exact sandboxed public receipt-clock diagnostic. Never a new source feed."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
PINS={
'CLOCK_MATRIX_PUBLIC.json':('7bec1466ccf5382862fde6aa76337cbcbf3f90e9831a276901424e31c9f49b4b',32451),
'PUBLIC_TRANSFER_MANIFEST.json':('3572b2f461fb2dd299eb575328175e765c1386f1fb7a8daeb8a0d7524b14f374',453),
'INDEPENDENT_VALIDATION.json':('58573d0958bbb1651de5316de38203d67d4add3358da72dc214c61e33ab5b55f',644),
'REPORT.md':('9aba81dd7f522f75a0cf51a9d13f09c84b8162044f543d6fc56fb41908ee966d',3834),
'source_clock_reconciliation.json':('72a5feb6347498512b39d7604104a134f4f7afc57618c8113a0538dd14a05b21',8271),
'source_clock_quality_payload.json':('001e1b21a41fd0138b7f9ec9f8267843d00b1f954e6a801cd1cca18aca56e042',43228),
}
MAX_READ=65536;DIGEST='991c7f4c7595e4e88ddc8c8ba12de2fbf5a703518ee8e5d7cf4bbd5581c14f65';SCHEMA='source_clock_quality_diagnostic_v1'
def closed(reason):return {'schema_id':SCHEMA,'status':'unavailable','reason':reason,'authorized':False,'read_only':True,'research_only':True,'source_feed':False,'source_registry_count_change':0,'promotion':False,'qualification':False,'alpha_claim':False,'pit_qualified':False,'audit_rows':0,'audit_caveats':0}
def plain(p):
 s=p.lstat();return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
 if name not in PINS or name!=Path(name).name:raise ValueError('invalid evidence name')
 sha,size=PINS[name]
 if not 0<size<=MAX_READ:raise ValueError('bound')
 path=ROOT/'data'/name
 if not all(plain(q) for q in [path,*path.parents]) or path.resolve()!=path or not path.is_file():raise ValueError('noncanonical evidence')
 if path.stat().st_size!=size:raise ValueError('size mismatch')
 with path.open('rb') as f:raw=f.read(size+1)
 if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('pin mismatch')
 return raw
def assemble():
 try:
  content={n:read_pinned(n) for n in PINS}
  m=json.loads(content['PUBLIC_TRANSFER_MANIFEST.json']);assert len(m)==3
  if any(PINS.get(x['name'])!=(x['sha256'].lower(),x['bytes']) for x in m):return closed('receipt_pin_mismatch')
  matrix=json.loads(content['CLOCK_MATRIX_PUBLIC.json']);recon=json.loads(content['source_clock_reconciliation.json']);validation=json.loads(content['INDEPENDENT_VALIDATION.json']);d=json.loads(content['source_clock_quality_payload.json'])
  if d['matrix']!=matrix or d['reconciliation']!=recon or validation['datasets']!=10 or validation['pit_certified'] is not False:return closed('source_mismatch')
  canon=json.dumps({k:v for k,v in d.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
  if d.get('schema_id')!=SCHEMA or d.get('payload_digest')!=DIGEST or hashlib.sha256(canon).hexdigest()!=DIGEST or d.get('audit_rows')!=10 or d.get('audit_caveats')!=6 or len(matrix['datasets'])!=10 or len(matrix['contradictions'])!=6 or d.get('source_registry_count_change')!=0 or d.get('source_feed') is not False or d.get('pit_qualified') is not False:return closed('scope_mismatch')
  return d
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,AssertionError):return closed('evidence_unavailable')
