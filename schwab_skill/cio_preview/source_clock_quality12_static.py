"""Future-only exact additive clock diagnostic; original v1 evidence remains immutable."""
from pathlib import Path
import hashlib,json,stat
from source_clock_quality_static import assemble as original_assemble
ROOT=Path(__file__).absolute().parent
PINS={'DELTA_DELTA_PUBLIC.json': ('dc61ac50695018f7c1827a49a6994825de6813f14bf30751ecc57ca37c8300a4', 23889), 'DELTA_PUBLIC_TRANSFER_MANIFEST.json': ('38ccc4d4b9c9498b48bfa0c3d87ef9e2779795e74dbb64beba5bab9a5bf08f00', 443), 'DELTA_REPORT.md': ('f96d69527d7064b24542378d0251b6699c12029901f9f335b6f4f109b0fd3fa6', 3018), 'DELTA_VALIDATION_RECEIPT.json': ('fda4fdc7135767442c0e73e8369ef26068c37f8864d666b01a45c9c5f6057c20', 1298), 'source_clock_quality12_payload.json': ('13702d234efffdefce61774fda66d7e23d8c792956120a60e0ee1e21926cbc63', 71199)}
SCHEMA='source_clock_quality_diagnostic_v2'
MAX_READ=73728
DIGEST='df6a77a92991ce6f8a08fd94af307ac0c1f0621a4c39d7db8b73381c9ba9e476'
def closed(reason):
 return {'schema_id':SCHEMA,'status':'unavailable','reason':reason,'authorized':False,'read_only':True,'research_only':True,'source_feed':False,'source_registry_count_change':0,'promotion':False,'qualification':False,'alpha_claim':False,'pit_qualified':False,'audit_rows':0,'blocked_access_count':0}
def plain(path):
 s=path.lstat();return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
 if name not in PINS or Path(name).name!=name:raise ValueError('invalid evidence name')
 sha,size=PINS[name]
 if not 0<size<=MAX_READ:raise ValueError('bounded read')
 path=ROOT/'data'/name
 if not all(plain(q) for q in [path,*path.parents]) or path.resolve()!=path or not path.is_file():raise ValueError('noncanonical evidence')
 if path.stat().st_size!=size:raise ValueError('size mismatch')
 with path.open('rb') as f:content=f.read(size+1)
 if len(content)!=size or hashlib.sha256(content).hexdigest()!=sha:raise ValueError('pin mismatch')
 return content
def assemble():
 try:
  original=original_assemble()
  if original.get('authorized') is not True or original.get('audit_rows')!=10:return closed('original_evidence_unavailable')
  content={n:read_pinned(n) for n in PINS}
  manifest=json.loads(content['DELTA_PUBLIC_TRANSFER_MANIFEST.json'])
  if len(manifest)!=3 or {x['name'] for x in manifest}!={'DELTA_PUBLIC.json','REPORT.md','VALIDATION_RECEIPT.json'}:return closed('manifest_scope_mismatch')
  # Original ZIP member named DELTA_PUBLIC.json receives the DELTA_ namespace prefix.
  if any(PINS.get('DELTA_'+x['name'])!=(x['sha256'].lower(),x['bytes']) for x in manifest):return closed('receipt_pin_mismatch')
  delta=json.loads(content['DELTA_DELTA_PUBLIC.json']); validation=json.loads(content['DELTA_VALIDATION_RECEIPT.json']); d=json.loads(content['source_clock_quality12_payload.json'])
  if d['original']!=original or d['additive_delta']!=delta or validation['passed']!=17 or validation['failed']!=0:return closed('source_mismatch')
  rows=delta['new_source_rows']; blocked=delta['blocked_access_evidence']
  if [x['dataset_id'] for x in rows]!=['bls_eci','fed_g19'] or [(x['coverage']['measured'],x['coverage']['denominator']) for x in rows]!=[(75,80),(283,299)] or any(x['raw_source']['desktop_raw'] is not None or x['vintage']['point_in_time'] is not False for x in rows):return closed('scope_mismatch')
  if blocked['http_status']!=403 or blocked['valid_source'] is not False or blocked['counted_as_dataset'] is not False or blocked['guidance_rows'] or blocked['clocks']['publication_release_utc'] is not None:return closed('access_note_mismatch')
  canon=json.dumps({k:v for k,v in d.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
  if d.get('schema_id')!=SCHEMA or d.get('payload_digest')!=DIGEST or hashlib.sha256(canon).hexdigest()!=DIGEST or d.get('audit_rows')!=12 or d.get('source_registry_count_change')!=0 or d.get('source_feed') is not False or d.get('pit_qualified') is not False:return closed('scope_mismatch')
  return d
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,AssertionError):return closed('evidence_unavailable')
