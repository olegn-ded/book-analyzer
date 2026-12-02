# library_report.py
# Пакетный анализ библиотеки: папка с книгами → сводная таблица CSV

import sys
import os
import glob
import csv
from datetime import datetime

from book_reader import read_book, BookReadError
from book_analyzer import analyze   # переиспользуем свои расчёты!

SUPPORTED = ("*.txt", "*.fb2", "*.zip", "*.epub", "*.docx", "*.docm")


def collect_files(folder):
    """Собирает все поддерживаемые файлы в папке"""
    files = []
    for mask in SUPPORTED:
        files.extend(glob.glob(os.path.join(folder, mask)))
    return sorted(files)


def analyze_library(folder):
    """Проходит по всем книгам, возвращает список строк и список ошибок"""
    rows = []
    errors = []

    files = collect_files(folder)
    if not files:
        return rows, ["В папке нет файлов .txt / .fb2 / .zip"]

    for path in files:
        name = os.path.basename(path)
        print(f"  читаю: {name} ...", end=" ")
        try:
            text = read_book(path)
            data = analyze(text, top_n=5)
        except BookReadError as e:
            print("ПРОПУСК")
            errors.append(f"{name}: {e}")
            continue          # битая книга не останавливает прогон
        except Exception as e:
            print("ОШИБКА")
            errors.append(f"{name}: неожиданная ошибка — {e}")
            continue

        dialogues = len(data["dash"]) + len(data["quoted"])
        per_1000 = round(dialogues / data["total_words"] * 1000, 1) if data["total_words"] else 0
        top_word = data["top_words"][0][0] if data["top_words"] else "—"

        rows.append({
            "Книга": os.path.splitext(name)[0],
            "Слов": data["total_words"],
            "Уникальных": data["unique_words"],
            "Разнообразие, %": round(data["diversity"], 1),
            "Реплик": dialogues,
            "Реплик на 1000 слов": per_1000,
            "Длинных предложений": len(data["long_sentences"]),
            "Чтение, мин": data["minutes"],
            "Топ-слово": top_word,
        })
        print(f"OK ({data['total_words']} слов)")

    # Сортируем: самые объёмные сверху
    rows.sort(key=lambda row: row["Слов"], reverse=True)
    return rows, errors


def save_csv(rows):
    """Сохраняет сводную таблицу для Excel"""
    os.makedirs("reports", exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    path = os.path.join("reports", f"library_{stamp}.csv")

    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    return path


def print_table(rows):
    """Печатает таблицу в терминал"""
    print("\n" + "=" * 78)
    print("📚 СВОДКА ПО БИБЛИОТЕКЕ")
    print("=" * 78)
    print(f"{'Книга':<28}{'Слов':>8}{'Разнообр.%':>12}{'Реплик/1000':>13}{'Мин':>8}")
    print("-" * 78)
    for r in rows:
        title = r["Книга"][:26]
        print(f"{title:<28}{r['Слов']:>8}{r['Разнообразие, %']:>12}"
              f"{r['Реплик на 1000 слов']:>13}{r['Чтение, мин']:>8}")
    print("=" * 78)


def main():
    if len(sys.argv) < 2:
        print("Использование: python library_report.py <папка_с_книгами>")
        print('Пример: python library_report.py "C:\\Books"')
        sys.exit(0)

    folder = sys.argv[1]
    if not os.path.isdir(folder):
        print(f"❌ Папка не найдена: {folder}")
        sys.exit(1)

    print(f"\n🔍 Сканируем: {folder}\n")
    rows, errors = analyze_library(folder)

    if not rows:
        print("\n❌ Не удалось обработать ни одной книги.")
        for e in errors:
            print("  •", e)
        sys.exit(1)

    print_table(rows)
    path = save_csv(rows)
    print(f"\n✅ Таблица сохранена: {path}")

    if errors:
        print(f"\n⚠️ Пропущено файлов: {len(errors)}")
        for e in errors:
            print("  •", e)


if __name__ == "__main__":
    main()