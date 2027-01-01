"""Tests for Unified PIT Data Layer read-only SQL guard, health, and verdict endpoints."""
from __future__ import annotations

import json
import pathlib

import pytest

from webapp import datalayer_service as dls


def test_readonly_sql_guard_allows_select_and_with():
    assert dls.validate_readonly_sql("SELECT 1;") == "SELECT 1"
    assert dls.validate_readonly_sql("  -- comment\nWITH t AS (SELECT 1) SELECT * FROM t") == "WITH t AS (SELECT 1) SELECT * FROM t"
    assert dls.validate_readonly_sql("SHOW TABLES") == "SHOW TABLES"
    assert dls.validate_readonly_sql("DESCRIBE v_verdicts") == "DESCRIBE v_verdicts"


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "   -- just a comment",
        "DROP TABLE v_verdicts",
        "DELETE FROM v_verdicts",
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET a = 1",
        "CREATE TABLE evil (x INT)",
        "COPY (SELECT 1) TO '/tmp/x.csv'",
        "ATTACH 'other.db' AS o",
        "PRAGMA enable_profiling",
        "SELECT 1; DROP TABLE t",
        "EXPLAIN DROP TABLE t",
    ],
)
def test_readonly_sql_guard_blocks_mutations_and_escapes(bad_sql: str):
    with pytest.raises(ValueError):
        dls.validate_readonly_sql(bad_sql)


def test_execute_readonly_query_and_verdicts_against_fixture_duckdb(tmp_path: pathlib.Path):
    duckdb = pytest.importorskip("duckdb")
    db_path = tmp_path / "tb_test.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute("""
        CREATE TABLE v_verdicts (
            ticker VARCHAR, session_date DATE, is_bench BOOLEAN,
            verdict VARCHAR, pass_count INTEGER, fail_count INTEGER, missing_q_count INTEGER,
            q1_capital_flow VARCHAR, q2_price_action VARCHAR, q3_catalyst VARCHAR, q4_business_inflect VARCHAR,
            iwm_regime VARCHAR, hard_catalyst_override BOOLEAN, liquidity_floor_status VARCHAR,
            close DOUBLE, stop DOUBLE, hard_stop_pct DOUBLE, size_scale DOUBLE, zone_status VARCHAR,
            catalyst_tier INTEGER, next_catalyst VARCHAR, next_catalyst_date DATE,
            flow_score DOUBLE, sue_eps DOUBLE, p_hit12_close_20d DOUBLE,
            missing_or_stale_streams VARCHAR, reason_line VARCHAR, verdict_disclaimer VARCHAR
        )
    """)
    con.execute("""
        INSERT INTO v_verdicts VALUES (
            'ETON', DATE '2026-12-30', TRUE,
            'WATCH', 3, 1, 0,
            'PASS', 'FAIL', 'PASS', 'PASS',
            'CASH', TRUE, 'PASS',
            62.43, 44.50, -25.0, 0.48, 'in_buy_zone',
            1, 'ET-105 PDUFA Jan 18, 2027', DATE '2027-01-18',
            56.8, 6.96, 0.14,
            'IWM_benchmark(stale:2026-11-16)',
            'Q1:PASS Q2:FAIL Q3:PASS Q4:PASS | Regime:CASH (hard-catalyst override)',
            'rules-based, not statistically proven'
        )
    """)
    con.close()

    res = dls.execute_readonly_query("SELECT ticker, verdict FROM v_verdicts", db_path=db_path)
    assert res["read_only"] is True
    assert res["row_count"] == 1
    assert res["rows"][0] == ["ETON", "WATCH"]

    nl_res = dls.execute_readonly_query(nl_query="show bench names with hard catalyst", db_path=db_path)
    assert nl_res["mode"] == "nl_hook"

    verdicts = dls.get_verdicts(scope="bench", db_path=db_path)
    assert verdicts["disclaimer"] == "rules-based, not statistically proven"
    assert verdicts["counts"]["WATCH"] == 1
    assert verdicts["items"][0]["ticker"] == "ETON"

    single = dls.get_ticker_verdict("ETON", db_path=db_path)
    assert single["found"] is True
    assert single["verdict"] == "WATCH"
    assert single["verdict_disclaimer"] == "rules-based, not statistically proven"

    missing = dls.get_ticker_verdict("ZZZZ", db_path=db_path)
    assert missing["found"] is False
    assert missing["verdict"] == "AVOID/NO-TRADE"
    assert missing["missing_q_count"] == 4


def test_health_reads_summary_json(tmp_path: pathlib.Path):
    summary = tmp_path / "checks_summary.json"
    summary.write_text(json.dumps({"totals": {"streams": 2, "pass": 2, "warn": 0, "fail": 0, "pit_leaks": 0}, "streams": []}), encoding="utf-8")
    out = dls.get_datalayer_health(summary_path=summary)
    assert out["available"] is True
    assert out["totals"]["pit_leaks"] == 0
