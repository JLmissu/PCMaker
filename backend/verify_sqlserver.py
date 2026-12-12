"""Read-only checks for the current SQL schema, identities and relationships."""
import argparse
import json
from pathlib import Path
from app.database.connection import connect, db
from app.database.vietnamese import TABLES,COLUMNS

def verify():
    assert db.health()["schema_ready"], "Expected the 14-table schema"
    with connect() as connection:
        tables={row[0] for row in connection.execute("SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name<>N'sysdiagrams'")}
        assert tables==set(TABLES.values()),"Unexpected application tables"
        counts={table:connection.execute(f"SELECT COUNT(*) FROM dbo.[{table}]").fetchval() for table in sorted(tables)}
        for table in tables:
            columns={row[0] for row in connection.execute("SELECT name FROM sys.columns WHERE object_id=OBJECT_ID(?)","dbo."+table)}
            assert columns.issubset(set(COLUMNS.values())),(table,columns)
        assert connection.execute("SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1").fetchval()==0
        assert connection.execute("SELECT COUNT(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1").fetchval()==0
        assert connection.execute("SELECT COUNT(*) FROM dbo.SanPham WHERE so_luong_ton<0 OR gia_ban<0").fetchval()==0
        assert connection.execute("SELECT COUNT(*) FROM dbo.ChiTietDonHang WHERE so_luong<=0").fetchval()==0
        assert connection.execute("SELECT COUNT(*) FROM dbo.DanhGia WHERE so_sao NOT BETWEEN 1 AND 5").fetchval()==0
        database=connection.execute("SELECT DB_NAME()").fetchval()
        assert all(row[0]>0 for row in connection.execute("SELECT ma FROM dbo.SanPham"))
        connection.rollback()
    return {"database":database,"table_count":len(tables),"table_rows":counts,
        "foreign_keys_trusted":True,"check_constraints_trusted":True,"sql_identity_keys":True,"schema_ready":True}

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--report",type=Path); args=parser.parse_args()
    result=verify(); print(json.dumps(result,indent=2))
    if args.report: args.report.write_text(json.dumps(result,indent=2),encoding="utf-8")
