"""Fixed sanitized BLS ECI release; no live access or caller path."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
MAX_READ=32768
PINS={'SANITIZED_ECI.json': ('8db31298202448677f672d0d2c974b057a16f91f848df74a752dba5cff02e91e', 20624), 'RECEIPT.json': ('24ac1d93c2631b9b707eac0e0d61f549781fadebfcbc9f2f23a5d20768f6a0b5', 566), 'INDEPENDENT_VALIDATION.json': ('ead3acfa545ee99df0ad10192cac659a7dbf9347e8d8c5b811801fea022954ea', 948), 'TEST_COUNTS.json': ('f0a3058576101e4a1037e1fb3261b2380734e2f0cacab07c4d8ae37fb901e5cf', 27171), 'PUBLIC_TRANSFER_MANIFEST.json': ('acedf28c1106fc4b9d2871c15e5df390db5f1894cd141c5c42f5dd4f9bb6e305', 876), 'eci_payload.json': ('72426be7686ea56a0d9060d7e34f9dd06320066d84044a7647022bc5e1b5d8c7', 4708)}
DIGEST="50667d0d49ecd4791a18dda6262823a5d5235b8974d88476bf8c9586e280a7d5"
KEYS=("three_month_seasonally_adjusted","twelve_month_not_seasonally_adjusted_current_dollar","twelve_month_not_seasonally_adjusted_constant_dollar")
def closed(reason):
    return {"schema_id":"research_bls_eci_table_a_v1","status":"unavailable","authorized":False,"reason":reason,"research_only":True,"read_only":True,"promotion":False,"alpha_claim":False,"pit_qualified":False,"latest_vintage_verified":False,"rows":[]}
def plain(path):
    s=path.lstat();return not(stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024)
def read_pinned(name):
    if name not in PINS:raise ValueError("unrecognized evidence")
    digest,n=PINS[name]
    if not 0<n<=MAX_READ:raise ValueError("invalid size")
    path=ROOT/"data"/name
    if not all(plain(x) for x in (path,*path.parents)) or path.resolve()!=path or not path.is_file() or path.stat().st_size!=n:raise ValueError("noncanonical evidence")
    with path.open("rb") as f:raw=f.read(n+1)
    if len(raw)!=n or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("evidence mismatch")
    return raw
def assemble():
    try:
        b={name:read_pinned(name) for name in PINS};s=json.loads(b["SANITIZED_ECI.json"]);receipt=json.loads(b["RECEIPT.json"]);v=json.loads(b["INDEPENDENT_VALIDATION.json"]);tests=json.loads(b["TEST_COUNTS.json"]);transfer=json.loads(b["PUBLIC_TRANSFER_MANIFEST.json"]);d=json.loads(b["eci_payload.json"])
        for e in transfer:
            if e["name"] in b and (e["bytes"]!=len(b[e["name"]]) or e["sha256"].lower()!=hashlib.sha256(b[e["name"]]).hexdigest()):return closed("transfer_mismatch")
        rows=[]
        for r in s["table_a_printed"]["rows"]:
            cells=[r[k][p] for k in KEYS for p in s["table_a_printed"]["period_columns"][k]]
            if any((x["printed"]=="-" and x["value"] is not None) or (x["printed"]!="-" and float(x["printed"])!=x["value"]) for x in cells):return closed("cell_mismatch")
            rows.append({"group":r["group_row"].replace(" ( 1 )",""),"measure":r["row_name"].replace(" ( 2 )",""),"cells":[x["value"] for x in cells]})
        if rows!=d["rows"] or len(rows)!=10 or sum(len(r["cells"]) for r in rows)!=80 or sum(x is None for r in rows for x in r["cells"])!=5:return closed("row_mismatch")
        if receipt["sha256"]!=v["source_sha256"] or receipt["bytes"]!=v["source_bytes"] or receipt["sha256"]!=d["laptop_raw_reported_sha256"] or receipt["source_url"]!=d["source_url"] or v["exact_cells"]!=80 or v["numeric_cells"]!=75 or tests["tests_passed"]!=257 or tests["tests_failed"]!=0:return closed("receipt_mismatch")
        if d["source_raw_local_bytes"] is not None or d["source_raw_local_sha256"] is not None or d["publication_utc_printed"] is not None or d["revision_amounts"] is not None:return closed("scope_mismatch")
        raw=json.dumps({k:x for k,x in d.items() if k!="payload_digest"},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
        if d["payload_digest"]!=DIGEST or hashlib.sha256(raw).hexdigest()!=DIGEST:return closed("payload_digest_mismatch")
        return d
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):return closed("evidence_unavailable")
