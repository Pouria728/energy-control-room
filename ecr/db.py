"""SQL Server access."""
import pyodbc

from . import config

pyodbc.pooling = False  # the assistant drops privileges for a whole session


def connect(database=None, autocommit=False):
    login = f"UID={config.USER};PWD={{{config.PASSWORD}}};" if config.USER else "Trusted_Connection=yes;"
    return pyodbc.connect(
        f"DRIVER={{{config.DRIVER}}};SERVER={config.SERVER};"
        f"DATABASE={database or config.DATABASE};{login}TrustServerCertificate=yes;",
        autocommit=autocommit,
        timeout=15,
    )


def setup():
    """Create the database and objects. Safe to run again."""
    with connect("master", autocommit=True) as con:
        exists = con.execute("select db_id(?)", config.DATABASE).fetchval()
        if exists is None:
            con.execute(f"create database [{config.DATABASE}] collate Latin1_General_100_CI_AS")
    sql = (config.ROOT / "sql" / "setup.sql").read_text(encoding="utf-8")
    con = connect(autocommit=True)
    try:
        for batch in sql.split("\nGO\n"):
            if batch.strip():
                con.execute(batch)
    finally:
        con.close()


def upsert(con, table, columns, keys, rows):
    """Insert new rows and update changed ones. `columns` maps name -> SQL type.

    The primary key on the target makes duplicates impossible even if two runs overlap.
    """
    if not rows:
        return 0
    names = list(columns)
    values = [n for n in names if n not in keys]
    cur = con.cursor()
    # Temp tables take the server's collation, which can differ from the database's.
    stage = [f"[{n}] {t}{' collate database_default' if 'char' in t else ''} null" for n, t in columns.items()]
    cur.execute(f"create table #stage ({', '.join(stage)})")
    cur.fast_executemany = True
    cur.executemany(f"insert into #stage values ({', '.join('?' * len(names))})", rows)
    cur.execute(f"""
        merge {table} with (holdlock) as t
        using #stage as s on {' and '.join(f't.[{k}] = s.[{k}]' for k in keys)}
        when matched and exists (
            select {', '.join(f's.[{v}]' for v in values)}
            except select {', '.join(f't.[{v}]' for v in values)})
          then update set {', '.join(f't.[{v}] = s.[{v}]' for v in values)}, t.updated_at = sysutcdatetime()
        when not matched then insert ({', '.join(f'[{n}]' for n in names)})
          values ({', '.join(f's.[{n}]' for n in names)});""")
    changed = cur.rowcount
    cur.execute("drop table #stage")
    return changed
