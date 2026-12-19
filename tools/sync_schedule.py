from __future__ import annotations

import argparse

from schedule_common import (
    apply_schedule,
    load_config,
    public_html_files,
    read_html,
    relative_path,
    write_html,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Синхронизировать расписание в исходных страницах; общий подвал получает его при сборке."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать изменения без записи файлов.",
    )
    args = parser.parse_args()

    config = load_config()
    free_run = config["free_run"]
    total_references = 0
    changed_files = 0

    for path in public_html_files():
        source = read_html(path)
        updated, references = apply_schedule(source, free_run)
        if not references:
            continue

        total_references += len(references)
        changed = updated != source
        status = "изменится" if changed else "совпадает"
        print(f"{relative_path(path)}: {len(references)} ссылок, {status}")

        if changed:
            changed_files += 1
            if not args.dry_run:
                write_html(path, updated)

    mode = "Проверено" if args.dry_run else "Синхронизировано"
    print(
        f"{mode}: {total_references} ссылок; "
        f"файлов с изменениями: {changed_files}; расписание: {free_run['dayOfWeek']}, {free_run['time']}, {free_run['place']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

