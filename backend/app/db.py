from contextlib import contextmanager
import mysql.connector
from mysql.connector import pooling
from app.config import AppConfig

_pool: pooling.MySQLConnectionPool | None = None


def init_db_pool(cfg: AppConfig) -> None:
    global _pool
    _pool = pooling.MySQLConnectionPool(
        pool_name="wryspy_pool",
        pool_size=8,
        host=cfg.mysql_host,
        port=cfg.mysql_port,
        database=cfg.mysql_database,
        user=cfg.mysql_user,
        password=cfg.mysql_password,
        autocommit=False,
    )


@contextmanager
def get_db():
    if _pool is None:
        raise RuntimeError("Database pool is not initialized")
    conn = _pool.get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
