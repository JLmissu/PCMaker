"""Self-contained SQL Server data export and restoration helpers."""
from datetime import date,datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import math
from app.database.connection import connect
from app.database.vietnamese import DATABASE_NAME,TABLES,COLUMNS

SQL_DIRECTORY=Path(__file__).resolve().parent/"database"/"sqlserver"
CURRENT_SQL_FILE=SQL_DIRECTORY/"QuanLyLinhKienMayTinh_SSMS22.sql"


def literal(value):
    if value is None: return "NULL"
    if isinstance(value,bool): return "1" if value else "0"
    if isinstance(value,datetime): return "CONVERT(DATETIME2(3),N'"+value.isoformat(timespec="milliseconds")+"',126)"
    if isinstance(value,date): return "CONVERT(DATE,N'"+value.isoformat()+"',126)"
    if isinstance(value,(int,float,Decimal)):
        if isinstance(value,float) and not math.isfinite(value) or isinstance(value,Decimal) and not value.is_finite():
            raise ValueError("Cannot export a non-finite SQL number")
        return str(value)
    return "N'"+str(value).replace("'","''")+"'"


def capture(database=None):
    result={}
    with connect(database) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        for table in TABLES.values():
            metadata=list(connection.execute("SELECT name,is_identity,is_computed FROM sys.columns WHERE object_id=OBJECT_ID(?) ORDER BY column_id","dbo."+table))
            columns=[row[0] for row in metadata if not row[2] and row[0] in set(COLUMNS.values())]
            identity=next((row[0] for row in metadata if row[1]),None)
            primary=[row[0] for row in connection.execute("""SELECT c.name FROM sys.indexes i
                JOIN sys.index_columns k ON k.object_id=i.object_id AND k.index_id=i.index_id
                JOIN sys.columns c ON c.object_id=k.object_id AND c.column_id=k.column_id
                WHERE i.object_id=OBJECT_ID(?) AND i.is_primary_key=1 ORDER BY k.key_ordinal""","dbo."+table)]
            if not columns or not primary: raise RuntimeError("Missing reviewed table or primary key: "+table)
            rows=[dict(zip(columns,row)) for row in connection.execute("SELECT "+",".join("["+column+"]" for column in columns)+f" FROM dbo.[{table}]")]
            result[table]={"columns":columns,"identity":identity,"primary_key":primary,"rows":rows}
        connection.rollback()
    return result


def fingerprint(snapshot):
    result={}
    for table,data in snapshot.items():
        rows=sorted(json.dumps(row,sort_keys=True,ensure_ascii=False,default=str) for row in data["rows"])
        result[table]=hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode("utf-8")).hexdigest()
    return result


def split_batches(script):
    """Recognize GO only outside literals, quoted identifiers and comments."""
    pending=[]
    quote=None
    comment_depth=0
    for line in script.splitlines(keepends=True):
        delimiter=re.fullmatch(r"\s*GO(?:\s+(\d+))?\s*(?:--[^\r\n]*)?[\r\n]*",line,re.IGNORECASE)
        if quote is None and not comment_depth and delimiter:
            count=int(delimiter.group(1) or "1")
            if not 1<=count<=1000:
                raise ValueError("Invalid GO repeat count")
            batch="".join(pending)
            if batch.strip():
                for _ in range(count):
                    yield batch
            pending=[]
            continue
        pending.append(line)
        position=0
        while position<len(line):
            pair=line[position:position+2]
            char=line[position]
            if comment_depth:
                if pair=="/*":
                    comment_depth+=1; position+=2; continue
                if pair=="*/":
                    comment_depth-=1; position+=2; continue
            elif quote:
                if char==quote:
                    if position+1<len(line) and line[position+1]==quote:
                        position+=2; continue
                    quote=None
            elif pair=="--":
                break
            elif pair=="/*":
                comment_depth=1; position+=2; continue
            elif char in {"'",'"',"["}:
                quote="]" if char=="[" else char
            position+=1
    if quote is not None or comment_depth:
        raise ValueError("Unterminated SQL literal, identifier or comment")
    batch="".join(pending)
    if batch.strip():
        yield batch


def database_batches(script,database_name):
    """Retarget only the known CREATE/USE header; business values stay intact."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,127}",database_name):
        raise ValueError("Invalid target database name")
    batches=list(split_batches(script))
    from app.database.vietnamese import TOKEN
    def header_tokens(batch):
        return [token.upper() for token in TOKEN.findall(batch) if not token.startswith(("--","/*"))]
    def header_matches(name):
        expected = ["USE [master];",
                    f"IF DB_ID(N'{name}') IS NULL EXEC(N'CREATE DATABASE [{name}]');",
                    f"USE [{name}];"]
        return all(header_tokens(batches[i]) == header_tokens(header) for i, header in enumerate(expected))
    if len(batches) < 3 or not any(header_matches(name) for name in (DATABASE_NAME, "QuanLyLinhKienMayTinh_14Bang")):
        raise ValueError("Expected a standalone WebPCMaker SQL script with the reviewed database header")
    batches[:3]=["USE [master];",
                 f"IF DB_ID(N'{database_name}') IS NULL EXEC(N'CREATE DATABASE [{database_name}]');",
                 f"USE [{database_name}];"]
    return batches


def restore(database_name,sql_file=CURRENT_SQL_FILE):
    path = Path(sql_file)
    if not path.is_file():
        raise FileNotFoundError(f"SQL export not found: {path}. Provide the path to a standalone SQL export.")
    batches=database_batches(path.read_text(encoding="utf-8-sig"),database_name)
    with connect("master",autocommit=True) as connection:
        try:
            for batch in batches:
                if not batch.strip(): continue
                cursor=connection.cursor().execute(batch)
                while cursor.nextset(): pass
        except BaseException:
            if connection.execute("SELECT XACT_STATE()").fetchval()!=0: connection.execute("ROLLBACK TRANSACTION")
            raise
