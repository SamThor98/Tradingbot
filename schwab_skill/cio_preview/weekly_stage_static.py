"""Fixed local artifact, no request-controlled path, no network or order behavior."""
from pathlib import Path
import hashlib
import stat

ROOT=Path(__file__).resolve().parent
SHA="c86d44effaf94f8808c5b2839f6af2f9acbb0335eb4f285c0ea36168d8cc7794"
SIZE=922377
CUTOFF="2026-12-29"
def read_weekly_stage(*, audience, as_of):
    if audience!="operator" or as_of!=CUTOFF:
        return None
    path=ROOT/"snapshot.json"
    try:
        if path.resolve()!=path.absolute():
            return None
        for part in (path,*path.parents):
            s=part.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024:
                return None
        if not path.is_file() or path.stat().st_size!=SIZE:
            return None
        with path.open("rb") as f: b=f.read(SIZE+1)
        return b if len(b)==SIZE and hashlib.sha256(b).hexdigest()==SHA else None
    except (OSError,RuntimeError):
        return None
