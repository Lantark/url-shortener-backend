"""Из корня проекта запустить python -m scripts.check_db."""

import sqlite3

from app.config import database_path


def main():
    path = database_path()
    print("Файл БД:", path)
    if not path.is_file():
        raise SystemExit("База не найдена. Сначала запустите Uvicorn из корня проекта.")
    with_mode = path.as_uri() + "?mode=ro"
    connection = sqlite3.connect(with_mode, uri=True)
    try:
        fields = connection.execute("PRAGMA table_info(links)").fetchall()
        if not fields:
            raise SystemExit("Таблица links отсутствует.")
        print("Таблица links")
        for _, name, kind, required, default, primary in fields:
            flags = "PK" if primary else "NOT NULL" if required else "NULL"
            print(f"  {name:18} {kind:13} {flags:9} {default or ''}")
        count = connection.execute("SELECT count(*) FROM links").fetchone()[0]
        print("Количество записей:", count)
        print("Проверка SQLite:", connection.execute("PRAGMA quick_check").fetchone()[0])
    finally:
        connection.close()


if __name__ == "__main__":
    main()
