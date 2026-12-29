"""Answer questions about the electricity data: question -> SQL -> result -> short answer.

  python -m ecr.assistant "What share of yesterday's power came from wind?"

Two independent guards keep it read-only:
  1. the database: queries run as assistant_reader, which can only SELECT from the report schema;
  2. this file: the query must parse as one SELECT over known report tables.
"""
import json
import sys
from datetime import date, datetime
from decimal import Decimal

import anthropic
import sqlglot
from sqlglot import exp

from . import config, db

MODEL = "claude-opus-5-6"
MAX_ROWS = 1000

NOTES = """
Notes on the data
- Mainland Spain. Times are local (Europe/Madrid) unless the column ends in _utc.
- demand_mwh in one hour equals the average MW in that hour, so peak_demand_mw is the highest hour.
- Prices are EUR per MWh. spot_price is the wholesale market; regulated_tariff is the household PVPC rate.
- daily_generation has one row per day and technology. technology values: Hydro, Nuclear, Coal, Fuel and gas,
  Steam turbine, Combined cycle gas, Wind, Solar PV, Solar thermal, Biofuels, Other renewables, Cogeneration,
  Non-renewable waste, Renewable waste. source_group values: Hydro, Nuclear, Coal, Gas, Wind, Solar,
  Cogeneration, Other renewable, Other non-renewable. "Solar" means the group, PV plus thermal.
- A share over several days is total MWh divided by total MWh, not the average of daily shares.
- hourly_forecast.model_mwh is the model, baseline_mwh is "same hour last week". Error columns are absolute
  percentage errors; average them for MAPE. run_type is 'backtest' (2026 test) or 'live'.
- Generation by technology exists per day only, not per hour.
""".strip()

RULES = """
You write Microsoft SQL Server 2022 queries for an electricity dataset.
Return one SELECT statement (WITH is allowed) that uses only the tables listed below, always written as
report.table_name. Return only the columns the question needs, and round nothing. Use TOP, not LIMIT.
"Yesterday" means the latest complete day given with the question. Weeks run Monday to Sunday.
If the tables cannot answer the question, set answerable to false, leave sql empty, and say why in reason.
Choose chart "line" for a series over time, "bar" for a comparison of categories, "none" for a single value.
""".strip()

QUERY_SCHEMA = {
    "type": "object",
    "properties": {
        "answerable": {"type": "boolean"},
        "sql": {"type": "string"},
        "reason": {"type": "string"},
        "chart": {"type": "string", "enum": ["none", "line", "bar"]},
    },
    "required": ["answerable", "sql", "reason", "chart"],
    "additionalProperties": False,
}


class UnsafeQuery(Exception):
    pass


def schema_text():
    con = db.connect()
    tables = {}
    for table, column, kind in con.execute(
            "select table_name, column_name, data_type from information_schema.columns "
            "where table_schema = 'report' order by table_name, ordinal_position"):
        tables.setdefault(table, []).append(f"{column} {kind}")
    con.close()
    return tables, "\n".join(f"report.{t} ({', '.join(c)})" for t, c in tables.items())


def check(sql, tables):
    """Reject anything that is not one plain SELECT over the report tables."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="tsql") if s]
    except sqlglot.errors.SqlglotError as exc:
        raise UnsafeQuery(f"the query does not parse: {exc}") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise UnsafeQuery("only one SELECT statement is allowed")
    tree = statements[0]
    if tree.find(exp.Into, exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Command):
        raise UnsafeQuery("the query must only read")
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if not table.db and name in ctes:
            continue
        if table.catalog or table.db.lower() != "report" or name not in tables:
            raise UnsafeQuery(f"table not allowed: {table.sql(dialect='tsql')}")


def plain(value):
    if isinstance(value, Decimal):
        return float(value)
    return value.isoformat(sep=" ") if isinstance(value, datetime) else str(value) if isinstance(value, date) else value


def run_query(sql):
    """Run as assistant_reader. NO REVERT means nothing in the query can regain the caller's rights."""
    con = db.connect(autocommit=True)
    try:
        con.timeout = 20
        con.execute("execute as user = 'assistant_reader' with no revert")
        cur = con.execute(sql)
        return [c[0] for c in cur.description], [[plain(v) for v in row] for row in cur.fetchmany(MAX_ROWS)]
    finally:
        con.close()


def call(client, system, content, schema=None):
    output = {"effort": "medium"}
    if schema:
        output["format"] = {"type": "json_schema", "schema": schema}
    response = client.beta.messages.create(
        model=MODEL, max_tokens=16000, system=system, output_config=output,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": content}])
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"the model returned no usable answer ({response.stop_reason})")
    return "".join(b.text for b in response.content if b.type == "text")


def latest_day():
    con = db.connect()
    day = con.execute("select max(local_date) from report.daily_summary").fetchval()
    con.close()
    return day


def write_query(question, client=None, attempts=2):
    """Question -> checked SQL and its rows. A failing query goes back once with the error message."""
    client = client or anthropic.Anthropic()
    tables, text = schema_text()
    system = f"{RULES}\n\nTables\n{text}\n\n{NOTES}"
    prompt = f"Latest complete day: {latest_day()}\nToday: {date.today()}\n\nQuestion: {question}"
    for attempt in range(attempts):
        plan = json.loads(call(client, system, prompt, QUERY_SCHEMA))
        if not plan["answerable"]:
            return {**plan, "columns": [], "rows": []}
        try:
            check(plan["sql"], tables)
            columns, rows = run_query(plan["sql"])
            return {**plan, "columns": columns, "rows": rows}
        except (UnsafeQuery, db.pyodbc.Error) as exc:
            error = str(exc)
            prompt += f"\n\nThis query failed:\n{plan['sql']}\nError: {error[:600]}\nWrite a corrected one."
    raise RuntimeError(f"no working query after {attempts} attempts: {error}")


def ask(question):
    client = anthropic.Anthropic()
    result = write_query(question, client)
    if not result["answerable"]:
        return {**result, "answer": result["reason"]}
    sample = {"columns": result["columns"], "rows": result["rows"][:60], "total_rows": len(result["rows"])}
    result["answer"] = call(
        client,
        "Answer the question in one to three plain sentences, in the language of the question, using only the "
        "query result. Give figures with units and sensible rounding, and name the date or period. If the result "
        "is empty, say that no data matched.",
        f"Question: {question}\n\nQuery: {result['sql']}\n\nResult: {json.dumps(sample, ensure_ascii=False)}")
    return result


if __name__ == "__main__":
    out = ask(" ".join(sys.argv[1:]))
    print(out["answer"], "\n\nQuery:\n" + out["sql"])
