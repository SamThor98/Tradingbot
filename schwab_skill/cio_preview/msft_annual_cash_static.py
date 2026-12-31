"""Fixed verified public MSFT annual cash candidate, no network or live access."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
NAME='msft_annual_cash.json'; SIZE=14148; MAX_READ=16384
SHA='f1c1f336f3373336fb73ce2e5ec11bc343c2468777cb62d8f86a8f281420a05b'
DIGEST='55df62d1f7dc01714489d139bc7780734fd1d4af03a8126434da6cf33130a183'
CUTOFF='2026-12-29'; SCHEMA='msft_annual_cash_conversion_candidate_v1'
def closed(reason):
 return {'schema_id':SCHEMA,'status':'unavailable','ticker':'MSFT','observation_cutoff':CUTOFF,'reason':reason,'authorized':False,'research_only':True,'read_only':True,'promotion':False,'alpha_claim':False,'pit_qualified':False,'latest_vintage_verified':False,'rows':[],'receipts':{}}
def plain(p):
 s=p.lstat();return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
 if name!=NAME or name!=Path(name).name or not 0<SIZE<=MAX_READ:raise ValueError('noncanonical evidence')
 path=ROOT/'out'/name
 if not all(plain(p) for p in [path,*path.parents]) or path.resolve()!=path or not path.is_file():raise ValueError('noncanonical evidence')
 with path.open('rb') as f:raw=f.read(SIZE+1)
 if len(raw)!=SIZE or hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('evidence mismatch')
 return raw
def assemble():
 try:
  d=json.loads(read_pinned(NAME))
  canonical=json.dumps({k:v for k,v in d.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
  if d.get('payload_digest')!=DIGEST or hashlib.sha256(canonical).hexdigest()!=DIGEST or d.get('schema_id')!=SCHEMA or d.get('ticker')!='MSFT' or d.get('observation_cutoff')!=CUTOFF or len(d['rows'])!=2 or len(d['receipts'])!=8 or d.get('promotion') is not False or d.get('pit_qualified') is not False or d.get('conventional_fcf') is not None:return closed('scope_mismatch')
  return d
 except (OSError,ValueError,RuntimeError,KeyError,TypeError):return closed('evidence_unavailable')
