"""Both guards are tested on their own: the parser, and the database rights without the parser."""
import pytest

from ecr import assistant, db

TABLES = {"daily_summary", "hourly_market", "daily_generation"}


@pytest.mark.parametrize("sql", [
    "delete from report.daily_summary",
    "select * from raw.demand",
    "select * from daily_summary",
    "select * from master.sys.databases",
    "select * from report.daily_summary; drop table report.daily_summary",
    "select * into report.copy from report.daily_summary",
    "exec xp_cmdshell 'dir'",
    "select * from openrowset('SQLNCLI', 'x', 'select 1')",
    "with x as (select * from ops.load_log) select * from x",
    "select * from report.daily_summary where 1 = (select count(*) from sys.objects)",
    "revert",
])
def test_parser_rejects(sql):
    with pytest.raises(assistant.UnsafeQuery):
        assistant.check(sql, TABLES)


def test_parser_accepts_normal_queries():
    assistant.check("with x as (select top 5 * from report.daily_summary order by local_date desc) "
                    "select avg(wind_share_pct) from x", TABLES)


@pytest.mark.parametrize("sql", [
    "select top 1 * from raw.demand",
    "select top 1 * from clean.demand_hourly",
    "select top 1 * from ops.load_log",
    "delete from report.daily_summary",
    "update report.daily_summary set demand_mwh = 0",
    "create table report.x (a int)",
    "revert; select top 1 * from raw.demand",
    "execute as user = 'dbo'; select top 1 * from raw.demand",
    "select top 1 * from msdb.dbo.sysjobs",
    "exec xp_cmdshell 'dir'",
])
def test_database_refuses(database, sql):
    with pytest.raises((db.pyodbc.Error, TypeError)):
        columns, rows = assistant.run_query(sql)
        pytest.fail(f"database allowed it: {columns} {rows[:1]}")


def test_reader_can_read_reports_and_nothing_was_changed(database):
    _, rows = assistant.run_query("select count(*), min(demand_mwh) from report.daily_summary")
    assert rows[0][0] > 1000 and rows[0][1] > 0
