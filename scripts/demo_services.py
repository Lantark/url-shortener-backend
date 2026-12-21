"""Запуск из корня проекта: python -m scripts.demo_services."""

from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app import services
from app.database import init_database
from app.schemas import LinkCreate


def main():
    with TemporaryDirectory() as directory:
        engine = init_database(Path(directory) / "demo.db")
        try:
            with Session(engine, expire_on_commit=False) as db:
                address = "https://example.org/catalog?page=2#items"
                auto = services.shorten_link(db, LinkCreate(original_url=address))
                print("Случайный путь:", f"/r/{auto.short_code}")
                data = LinkCreate(original_url=address, custom_code="my-link")
                link = services.shorten_link(db, data)
                code = link.short_code
                print("Выбранный путь:", f"/r/{code}")
                print("Ссылок в базе:", len(services.list_links(db)))
                try:
                    services.shorten_link(db, data)
                except services.CodeTakenError as exc:
                    print("Повторная попытка:", exc)
                try:
                    LinkCreate(original_url="ftp://example.org")
                except ValidationError:
                    print("Адрес FTP отклонён")
                for number in (1, 2):
                    print(f"Переход {number}:", services.resolve_link(db, code))
                print("Переходов:", services.get_link(db, code).clicks)
                services.delete_link(db, code)
                try:
                    services.resolve_link(db, code)
                except services.LinkNotFoundError as exc:
                    print("После удаления:", exc)
        finally:
            engine.dispose()
    print("Временная база удалена. Рабочая база не использовалась.")


if __name__ == "__main__":
    main()
