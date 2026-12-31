"""Pinned, bounded, immutable public Treasury evidence; no live fetch."""
from pathlib import Path
import hashlib, stat
ROOT=Path(__file__).resolve().parent
CUTOFF="2026-12-29"
SIZE=5304
SHA="9e2fff24977e81f61a94916aa3aac5ef00e5244a85e0a72cdc3d8842097cd45f"
def read_curve(*, audience, as_of):
    if audience!="operator" or as_of!=CUTOFF: return None
    path=ROOT/"treasury_curve.json"
    try:
        if path.resolve()!=path.absolute(): return None
        for part in (path,*path.parents):
            s=part.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024: return None
        if not path.is_file() or path.stat().st_size!=SIZE: return None
        with path.open("rb") as f: b=f.read(SIZE+1)
        return b if len(b)==SIZE and hashlib.sha256(b).hexdigest()==SHA else None
    except (OSError,RuntimeError): return None
