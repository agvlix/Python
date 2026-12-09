import argparse
from typing import Optional

from printer import Printer
from storage import (
    build_stats_text,
    create_spread_record,
    delete_record_by_id,
    draw_daily_record,
    load_data,
    search_records_data,
)

try:
    import click
except ImportError:
    click = None

try:
    import typer
except ImportError:
    typer = None


def run_print_action(filename: str = "records_report.pdf", qr_text: str | None = None) -> str:
    printer = Printer()
    saved_path = printer.generate_pdf(load_data(), filename=filename, qr_text=qr_text)
    return str(saved_path)


def run_repl() -> int:
    while True:
        print("\nМеню (REPL):")
        print("  1 / add    - Створити новий розклад")
        print("  2 / daily  - Карта дня")
        print("  3 / list   - Показати всі записи")
        print("  4 / search - Пошук")
        print("  5 / stats  - Статистика")
        print("  6 / print  - Експортувати записи у PDF")
        print("  7 / exit   - Вийти")
        choice = input("\nОберіть команду: ").strip().lower()

        if choice in ("1", "add"):
            q = input("Введіть своє питання: ")
            ok, msg, rec = create_spread_record(q)
            if not ok or rec is None:
                print(f"[!] Помилка: {msg}")
            else:
                print(f"Карта: {rec['card']} — {rec['sphere_meaning']}")
        elif choice in ("2", "daily"):
            rec = draw_daily_record()
            print(f"Карта дня: {rec['card']} — {rec['sphere_meaning']}")
        elif choice in ("3", "list"):
            records = load_data()
            if not records:
                print("[!] Записів немає.")
            for r in records:
                status = r.get("status") or ("Виконано" if r.get("done") else "Активний")
                print(f"#{r['id']} [{status}] {r['card']} — {r['question']}")
        elif choice in ("4", "search"):
            q = input("Ключове слово: ")
            ok, err, found = search_records_data(q)
            if not ok:
                print(f"[!] Помилка: {err}")
            elif not found:
                print("[!] Нічого не знайдено.")
            else:
                for r in found:
                    print(f"#{r['id']} {r['card']} — {r['question']}")
        elif choice in ("5", "stats"):
            print("\n" + build_stats_text(load_data()))
        elif choice in ("6", "print"):
            fname = input("Назва PDF-файлу [records_report.pdf]: ").strip() or "records_report.pdf"
            path = run_print_action(filename=fname)
            print(f"[OK] PDF збережено: {path}")
        elif choice in ("7", "exit", "quit"):
            break
        else:
            print("[!] Невідома команда.")
    return 0


def run_cli(args: argparse.Namespace) -> int:
    cmd = getattr(args, "command", None)
    if cmd == "print":
        path = run_print_action(
            filename=getattr(args, "output", "records_report.pdf"),
            qr_text=getattr(args, "qr", None),
        )
        print(f"[OK] PDF збережено: {path}")
        return 0
    if cmd == "delete" and getattr(args, "id", None) is not None:
        if delete_record_by_id(args.id):
            print(f"[OK] Запис #{args.id} видалено.")
            return 0
        print(f"[!] Запис #{args.id} не знайдено.")
        return 1
    return run_repl()


if click is not None:
    @click.group(name="click-app")
    def click_cli() -> None:
        """CLI на Click."""

    @click_cli.command(name="print")
    @click.option("--output", "-o", default="records_report.pdf", show_default=True, help="Назва PDF-файлу")
    @click.option("--qr", default=None, help="Текст для QR-коду")
    def click_print(output: str, qr: str | None) -> None:
        path = run_print_action(filename=output, qr_text=qr)
        click.echo(f"[OK] PDF збережено: {path}")
else:
    click_cli = None


if typer is not None:
    typer_cli = typer.Typer(help="CLI на Typer.")

    @typer_cli.command(name="print")
    def typer_print(
        output: str = typer.Option("records_report.pdf", "--output", "-o", help="Назва PDF-файлу"),
        qr: Optional[str] = typer.Option(None, "--qr", help="Текст для QR-коду"),
    ) -> None:
        path = run_print_action(filename=output, qr_text=qr)
        typer.echo(f"[OK] PDF збережено: {path}")
else:
    typer_cli = None


if __name__ == "__main__":
    run_repl()