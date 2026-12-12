"""SQL Server connections. Each operation owns its connection and transaction."""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
import pyodbc
from app import config
from app.database.vietnamese import TABLES, translate_sql, logical_column, decode_value


def odbc_value(value):
    return "{" + str(value).replace("}", "}}") + "}"


def connection_string(database=None):
    parts = [f"DRIVER={odbc_value(config.SQL_DRIVER)}", f"SERVER={odbc_value(config.SQL_SERVER)}",
             f"DATABASE={odbc_value(database or config.SQL_DATABASE)}", f"Encrypt={config.SQL_ENCRYPT}",
             f"TrustServerCertificate={config.SQL_TRUST_SERVER_CERTIFICATE}"]
    if config.SQL_TRUSTED_CONNECTION:
        parts.append("Trusted_Connection=yes")
    else:
        parts.extend([f"UID={odbc_value(config.SQL_USERNAME)}", f"PWD={odbc_value(config.SQL_PASSWORD)}"])
    return ";".join(parts)


def connect(database=None, autocommit=False):
    connection = pyodbc.connect(connection_string(database), timeout=config.SQL_TIMEOUT, autocommit=autocommit)
    connection.timeout = config.SQL_TIMEOUT
    return connection


def json_value(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class Session:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        sql, params = translate_sql(sql, params)
        return self.connection.cursor().execute(sql, *params)

    def all(self, sql, params=()):
        cursor = self.execute(sql, params)
        columns = [logical_column(column[0]) for column in cursor.description]
        return [{key: decode_value(key, json_value(value)) for key, value in zip(columns, row)} for row in cursor.fetchall()]

    def one(self, sql, params=()):
        rows = self.all(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql, params=()):
        cursor = self.execute(sql, params)
        value = cursor.fetchval()
        return decode_value(logical_column(cursor.description[0][0]), value)

    def insert(self, table, values):
        # Identifiers come exclusively from application code, values are parameters.
        if not values:
            return int(self.scalar(f"INSERT INTO dbo.[{table}] OUTPUT INSERTED.id DEFAULT VALUES"))
        columns = ",".join(f"[{key}]" for key in values)
        marks = ",".join("?" for _ in values)
        return int(self.scalar(f"INSERT INTO dbo.[{table}] ({columns}) OUTPUT INSERTED.id VALUES ({marks})", tuple(values.values())))


class Database:
    @contextmanager
    def session(self):
        connection = connect()
        try:
            connection.execute("SET XACT_ABORT ON")
            yield Session(connection)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    async def run(self, function, *args, **kwargs):
        return await asyncio.to_thread(function, *args, **kwargs)

    def health(self):
        with self.session() as session:
            cursor = session.connection.execute("""
                SELECT DB_NAME(), t.name, c.name
                FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
                WHERE t.schema_id=SCHEMA_ID('dbo') AND t.is_ms_shipped=0
            """)
            database = {}
            name = None
            for name, table, column in cursor:
                database.setdefault(table, set()).add(column)
            required = {
                "SanPham": {"duong_dan_san_pham", "hinh_anh", "nguon_gia", "lich_su_gia"},
                "DanhMuc": {"mau_thong_so"}, "GioHang": {"danh_sach_san_pham", "danh_sach_bo_pc"},
                "DonHang": {"ma_giao_dich", "ngay_thanh_toan", "dia_chi_nguoi_nhan"},
                "ChiTietDonHang": {"ma_nhom_pc", "ten_nhom_pc", "so_luong_bo"},
                "CauHinhMayTinh": {"loai_cau_hinh", "danh_sach_linh_kien", "danh_sach_loi"},
                "PhieuKho": {"danh_sach_bien_dong"}, "HoiThoaiTuVan": {"tin_nhan"},
                "LanThuThapGia": {"nhat_ky"}, "YeuCauBaoHanh": {"hinh_anh_loi", "lich_su_xu_ly"},
            }
            ready = set(TABLES.values()) == database.keys() - {"sysdiagrams"} and all(
                names <= database.get(table, set()) for table, names in required.items()
            )
            return {"database_name": name, "schema_ready": ready}


db = Database()


async def get_database():
    return db
