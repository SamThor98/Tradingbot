"""Map every built code to an SEC CIK (for SIC sector/group and filed-date fundamentals). Research only.
Active codes: SEC company_tickers.json by ticker. All codes (fallback / delisted): HF fundamentals companies by
symbol + name similarity + period overlap with the code's bars, else a unique exact normalized-name match
(EDGAR cik-lookup names) with period overlap. Same matcher as the v2 compact cik_map.py."""

import json
import re

import pandas as pd

ROOT = "/workspace/eodhd-data/us_all"
STOP = {
    "INC",
    "CORP",
    "CORPORATION",
    "CO",
    "COMPANY",
    "LTD",
    "LIMITED",
    "PLC",
    "HOLDINGS",
    "HOLDING",
    "GROUP",
    "THE",
    "CL",
    "CLASS",
    "A",
    "B",
    "C",
    "NEW",
    "DEL",
    "DE",
    "LLC",
    "LP",
    "INCORPORATED",
    "NV",
    "SA",
    "AG",
    "COS",
    "INTL",
    "INTERNATIONAL",
    "ORD",
    "SHS",
    "COM",
    "N",
    "V",
    "MD",
    "PA",
    "NY",
    "OF",
    "COMMON",
    "STOCK",
}


def norm(s):
    s = str(s or "").upper().replace("&", " AND ")
    s = re.sub(r"/[A-Z]{2,3}/?", " ", s)
    s = re.sub(r"\b([A-Z])\.? ([A-Z])\.?\b", r"\1\2", s)
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return " ".join(t for t in s.split() if t not in STOP)


def toks(s):
    return set(norm(s).split())


def sim(a, b):
    A, B = toks(a), toks(b)
    return len(A & B) / min(len(A), len(B)) if A and B else 0.0


summ = json.load(open(f"{ROOT}/build_summary.json"))["per_code"]
cands = pd.read_csv(f"{ROOT}/meta/candidates.csv", keep_default_na=False).set_index("Code")
comp = pd.read_parquet("/tmp/sec_hf/companies.parquet")
comp["cik"] = comp.cik.astype(str).str.zfill(10)
comp["sym"] = comp.symbol.fillna("").str.upper().str.replace(".", "-", regex=False)
comp["p0"] = pd.to_datetime(comp.first_period_end, errors="coerce")
comp["p1"] = pd.to_datetime(comp.last_period_end, errors="coerce")
compi = comp.set_index("cik")
by_sym = comp.groupby("sym").cik.apply(list).to_dict()
names_by_cik, ciks_by_norm = {}, {}
for line in open("/workspace/tb_v3smid_work/cik-lookup-data.txt", encoding="latin-1"):
    m = re.match(r"^(.*):(\d{10}):$", line.rstrip("\n"))
    if m and m.group(2) in compi.index:
        names_by_cik.setdefault(m.group(2), set()).add(m.group(1))
        ciks_by_norm.setdefault(norm(m.group(1)), set()).add(m.group(2))
for cik, nm in zip(comp.cik, comp.entity_name):
    names_by_cik.setdefault(cik, set()).add(str(nm))
    ciks_by_norm.setdefault(norm(nm), set()).add(cik)
sec_t = json.load(open("/workspace/tb_v3smid_work/company_tickers.json"))
sec_by_t = {}
for v in sec_t.values():
    sec_by_t.setdefault(str(v["ticker"]).upper().replace(".", "-"), str(v["cik_str"]).zfill(10))
rows = []
for code, info in summ.items():
    if not info or not info.get("rows"):
        continue
    name = cands.loc[code, "Name"] if code in cands.index else ""
    listing = cands.loc[code, "listing"] if code in cands.index else ""
    s0, s1 = pd.Timestamp(info["first"]), pd.Timestamp(info["last"])
    base = code.split("_")[0]

    def overlap(cik):
        if cik not in compi.index:
            return -1
        r = compi.loc[cik]
        if pd.isna(r.p0) or pd.isna(r.p1):
            return -1
        return (min(r.p1, s1 + pd.DateOffset(months=6)) - max(r.p0, s0 - pd.DateOffset(years=1))).days

    def namesim(cik):
        return max((sim(name, b) for b in names_by_cik.get(cik, ())), default=0.0)

    pick, how = None, None
    if listing == "active" and "_" not in code and base in sec_by_t:
        pick, how = sec_by_t[base], "sec_ticker"
    if pick is None:
        for cik in by_sym.get(base, []):
            if overlap(cik) > 180 and namesim(cik) >= 0.5:
                pick, how = cik, "symbol+name"
                break
    if pick is None:
        cs = [c for c in ciks_by_norm.get(norm(name), set()) if overlap(c) > 180]
        if len(cs) == 1:
            pick, how = cs[0], "name_exact"
        elif len(cs) > 1:
            how = "ambiguous"
    rows.append(dict(code=code, cik=pick, how=how or "unmatched", name=name, listing=listing))
out = pd.DataFrame(rows)
out.to_csv(f"{ROOT}/cik_map.csv", index=False)
print(out.how.value_counts().to_dict())
print(out.groupby("listing").cik.apply(lambda s: round(s.notna().mean(), 3)).to_dict())
