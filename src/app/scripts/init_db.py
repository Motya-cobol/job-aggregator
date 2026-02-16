from __future__ import annotations

from app.settings import Settings
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.schema import init_db, schema_health


def main() -> None:
    settings = Settings()
    conn = connect(settings.db_path)
    init_db(conn)
    health = schema_health(conn)
    conn.close()

    print("DB initialized OK")
    print(f"DB_PATH={settings.db_path}")
    print(f"tables_ok={health['tables_ok']}")
    print(f"fts_ok={health['fts_ok']}")


if __name__ == "__main__":
    main()
