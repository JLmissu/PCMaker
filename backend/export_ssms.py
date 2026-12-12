"""Export the current Vietnamese SQL Server database into a standalone T-SQL file."""
import argparse
import hashlib
import json
from pathlib import Path
from sql_data import SQL_DIRECTORY,CURRENT_SQL_FILE as SQL_FILE,capture,fingerprint,literal
from app.database.vietnamese import DATABASE_NAME,TABLES

def export(output=SQL_FILE,*,catalog_only=False):
    snapshot=capture()
    if catalog_only:
        for table,data in snapshot.items():
            if table not in {"DanhMuc","SanPham","ThongSoSanPham"}:
                data["rows"]=[]
    schema=(SQL_DIRECTORY/"schema_14.sql").read_text(encoding="utf-8")
    lines=[
        ("-- Danh muc linh kien va lich su gia; khong gom tai khoan, don hang, gio hang. Chay bang F5 trong SSMS 22." if catalog_only else
         "-- Du lieu hien tai cua QuanLyLinhKienMayTinh. Chay toan bo file bang F5 trong SSMS 22."),
        "-- Khong can Python hoac SQLCMD Mode de chay file nay.",
        f"-- Khoi tao {len(TABLES)} bang. Chay lai khong reset du lieu.",
        "USE [master];","GO",
        f"IF DB_ID(N'{DATABASE_NAME}') IS NULL EXEC(N'CREATE DATABASE [{DATABASE_NAME}]');","GO",
        f"USE [{DATABASE_NAME}];","GO",
        "SET NOCOUNT ON; SET XACT_ABORT ON;",
        "SET ANSI_NULLS ON; SET QUOTED_IDENTIFIER ON; SET ANSI_PADDING ON;",
        "SET ANSI_WARNINGS ON; SET ARITHABORT ON; SET CONCAT_NULL_YIELDS_NULL ON; SET NUMERIC_ROUNDABORT OFF;",
        "BEGIN TRY","BEGIN TRANSACTION;",
        "IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name<>N'sysdiagrams')",
        " EXEC(N'"+schema.replace("'","''")+"');",
        "ELSE IF COL_LENGTH(N'dbo.SanPham',N'lich_su_gia') IS NULL OR COL_LENGTH(N'dbo.GioHang',N'danh_sach_san_pham') IS NULL",
        " THROW 51000, N'Can database dich co schema 14 bang.', 1;",
    ]
    for table,data in snapshot.items():
        if not data["rows"]: continue
        data_lines=["-- Du lieu bang "+table]
        if data["identity"]: data_lines.append(f"SET IDENTITY_INSERT dbo.[{table}] ON;")
        columns=",".join("["+column+"]" for column in data["columns"])
        for row in data["rows"]:
            where=" AND ".join("["+column+"]="+literal(row[column]) for column in data["primary_key"])
            data_lines.append(f"IF NOT EXISTS(SELECT 1 FROM dbo.[{table}] WHERE {where})")
            payload=",".join(literal(row[column]) for column in data["columns"])
            data_lines.append(f"INSERT INTO dbo.[{table}] ({columns}) VALUES ({payload});")
        if data["identity"]: data_lines.append(f"SET IDENTITY_INSERT dbo.[{table}] OFF;")
        # Compile each insert batch after creating the target tables.
        lines.append("EXEC(N'"+"\n".join(data_lines).replace("'","''")+"');")
    lines+=["COMMIT TRANSACTION;","END TRY","BEGIN CATCH","IF XACT_STATE()<>0 ROLLBACK TRANSACTION;","THROW;","END CATCH;",
        "SELECT DB_NAME() AS ten_co_so_du_lieu, (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')) AS so_bang,",
        " (SELECT COUNT(*) FROM dbo.DanhMuc) AS so_danh_muc, (SELECT COUNT(*) FROM dbo.SanPham) AS so_san_pham,",
        " (SELECT COUNT(*) FROM dbo.SanPham p CROSS APPLY OPENJSON(p.lich_su_gia)) AS so_su_kien_gia;",
        f"PRINT N'Hoan thanh. Refresh Databases > {DATABASE_NAME} > Tables.';","GO",""]
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text("\n".join(lines),encoding="utf-8-sig")
    report={"file":str(output),"database":DATABASE_NAME,"bytes":output.stat().st_size,
        "sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"table_rows":{table:len(data["rows"]) for table,data in snapshot.items()},
        "business_sha256":fingerprint(snapshot),"table_count":len(TABLES)}
    manifest=SQL_DIRECTORY/"ssms_export_14_manifest.json" if output.resolve()==SQL_FILE.resolve() else output.with_name(output.stem+"_manifest.json")
    manifest.write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--output",type=Path,default=SQL_FILE)
    parser.add_argument("--catalog-only",action="store_true",help="Chỉ xuất danh mục, linh kiện, ảnh, nguồn, thông số và lịch sử giá; bỏ dữ liệu tài khoản/đơn hàng")
    args=parser.parse_args()
    report=export(args.output,catalog_only=args.catalog_only)
    print(json.dumps({key:report[key] for key in ("file","bytes","database","table_count","table_rows")},indent=2))
