"""Initialize an empty SQL Server database with the 14-table schema."""
import re
from pathlib import Path
from app import config
from app.database.connection import connect, db

def init_database():
    name=config.SQL_DATABASE
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,127}",name):
        raise ValueError("SQL_DATABASE must be a simple SQL identifier")
    with connect("master",autocommit=True) as connection:
        if connection.execute("SELECT DB_ID(?)",name).fetchval() is None:
            connection.execute(f"CREATE DATABASE [{name}]")
    with db.session() as session:
        connection = session.connection
        lock = connection.execute("""
            DECLARE @result int;
            EXEC @result = sys.sp_getapplock @Resource=N'PCMaker.InitSchema14', @LockMode='Exclusive',
                 @LockOwner='Transaction', @LockTimeout=5000;
            SELECT @result;
        """).fetchval()
        if lock < 0:
            raise RuntimeError("Could not lock the database for initialization")
        count = connection.execute("""
            SELECT COUNT(*) FROM sys.tables
            WHERE schema_id=SCHEMA_ID('dbo') AND is_ms_shipped=0 AND name<>'sysdiagrams'
        """).fetchval()
        if count:
            if not db.health()["schema_ready"]:
                raise RuntimeError("Database already contains a different schema; use a new database")
        else:
            schema = Path(__file__).resolve().parent / "database" / "sqlserver" / "schema_14.sql"
            cursor = connection.cursor().execute(schema.read_text(encoding="utf-8"))
            while cursor.nextset():
                pass
    print(f"SQL Server database {name} is ready.")

if __name__=="__main__":
    init_database()
