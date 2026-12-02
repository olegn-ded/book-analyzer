# book_analyzer.py — версия 4.0
# Диалоги + длинные предложения + частотный анализ слов + отчёт в файл

import sys
import os
import re
from datetime import datetime
from collections import Counter
import csv

# === НАСТРОЙКИ ===
LONG_SENTENCE_LIMIT = 60      # символов для "атмосферного" предложения
READING_SPEED_WPM = 180       # слов в минуту
MAX_SHOW = 10                 # примеров в терминале
TOP_N = 25                    # сколько слов в топе по умолчанию
MIN_WORD_LEN = 3              # короче — считаем мусором
BAR_WIDTH = 20                # ширина полоски в диаграмме

# Стоп-слова: служебные части речи, которые не говорят о стиле автора
STOPWORDS = {
    "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как", "а",
    "то", "все", "она", "так", "его", "но", "да", "ты", "к", "у", "же",
    "вы", "за", "бы", "по", "только", "ее", "мне", "было", "вот", "от",
    "меня", "еще", "нет", "о", "из", "ему", "теперь", "когда", "даже",
    "ну", "вдруг", "ли", "если", "уже", "или", "ни", "быть", "был",
    "него", "до", "вас", "нибудь", "опять", "уж", "вам", "ведь", "там",
    "потом", "себя", "ничего", "ей", "может", "они", "тут", "где", "есть",
    "надо", "ней", "для", "мы", "тебя", "их", "чем", "была", "сам",
    "чтоб", "без", "будто", "чего", "раз", "тоже", "себе", "под",
    "будет", "ж", "тогда", "кто", "этот", "того", "потому", "этого",
    "какой", "совсем", "ним", "здесь", "этом", "один", "почти", "мой",
    "тем", "чтобы", "нее", "были", "куда", "зачем", "всех", "никогда",
    "можно", "при", "наконец", "два", "об", "другой", "хоть", "после",
    "над", "больше", "тот", "через", "эти", "нас", "про", "всего",
    "них", "какая", "много", "разве", "три", "эту", "моя", "впрочем",
    "хорошо", "свою", "этой", "перед", "иногда", "лучше", "чуть",
    "том", "нельзя", "такой", "им", "более", "всегда", "конечно",
    "всю", "между", "это", "эты", "the", "and", "of", "to", "in"
}

# === РЕГУЛЯРНЫЕ ВЫРАЖЕНИЯ ===
DASH_RE = re.compile(r'^\s*[—–-]\s*\S.*$', re.MULTILINE)
QUOTE_PATTERNS = [
    re.compile(r'«([^»\n]{3,})»'),
    re.compile(r'"([^"\n]{3,})"')
]
SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?…])\s+')
WORD_RE = re.compile(r'[А-Яа-яЁёA-Za-z]+(?:-[А-Яа-яЁёA-Za-z]+)*')
NAME_RE = re.compile(r'\b[А-ЯЁ][а-яё]{3,}\b')


def show_help():
    print("=" * 60)
    print("📖 АНАЛИЗАТОР КНИГ v4.0")
    print("=" * 60)
    print("Использование:")
    print("  python book_analyzer.py <файл.txt> [размер_топа]")
    print()
    print("Примеры:")
    print("  python book_analyzer.py sample.txt")
    print("  python book_analyzer.py sample.txt 30")
    print('  python book_analyzer.py "C:\\Books\\Piknik.txt" 25')
    print()
    print("Полный отчёт сохраняется в папку reports/")
    print("=" * 60)


def read_text(filename):
    if not os.path.exists(filename):
        print(f"❌ Файл не найден: {filename}")
        return None
    try:
        with open(filename, "r", encoding="utf-8") as file:
            return file.read()
    except UnicodeDecodeError:
        print("❌ Кодировка не UTF-8. Пересохраните файл в UTF-8.")
        return None
    except Exception as e:
        print(f"❌ Ошибка чтения: {e}")
        return None


def find_dash_dialogues(text):
    return [line.strip() for line in DASH_RE.findall(text)]


def find_quoted_dialogues(text):
    found = []
    for pattern in QUOTE_PATTERNS:
        found.extend(pattern.findall(text))
    return [f'«{line.strip()}»' for line in found]


def find_long_sentences(text):
    flat_text = re.sub(r'\s+', ' ', text)
    sentences = SENTENCE_SPLIT_RE.split(flat_text)
    return [s.strip() for s in sentences if len(s.strip()) > LONG_SENTENCE_LIMIT]


def analyze(text, top_n):
    """СЧИТАЕТ все данные. Ничего не печатает — только возвращает результат."""
    words = WORD_RE.findall(text)
    lowered = [w.lower() for w in words]

    # Отбрасываем мусор и стоп-слова
    meaningful = [w for w in lowered if len(w) >= MIN_WORD_LEN and w not in STOPWORDS]
    freq = Counter(meaningful)

    total_words = len(lowered)
    unique_words = len(set(lowered))
    diversity = (unique_words / total_words * 100) if total_words else 0

    # Возможные имена персонажей (эвристика, не истина!)
    names_raw = NAME_RE.findall(text)
    names_clean = [n for n in names_raw if n.lower() not in STOPWORDS]
    names_top = Counter(names_clean).most_common(8)

    return {
        "chars": len(text),
        "total_words": total_words,
        "unique_words": unique_words,
        "diversity": diversity,
        "minutes": round(total_words / READING_SPEED_WPM, 1),
        "dash": find_dash_dialogues(text),
        "quoted": find_quoted_dialogues(text),
        "long_sentences": find_long_sentences(text),
        "top_words": freq.most_common(top_n),
        "names": names_top
    }


def bar(count, max_count):
    """Рисует полоску диаграммы символами"""
    if max_count <= 0:
        return ""
    return "█" * max(1, round(count / max_count * BAR_WIDTH))


def build_report(filename, d):
    """СОБИРАЕТ текстовый отчёт"""
    lines = []
    lines.append("=" * 60)
    lines.append("📖 ОТЧЁТ ПО АНАЛИЗУ ТЕКСТА")
    lines.append("=" * 60)
    lines.append(f"Файл: {filename}")
    lines.append(f"Дата анализа: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    lines.append("")
    lines.append("📊 СТАТИСТИКА")
    lines.append(f"  Символов: {d['chars']}")
    lines.append(f"  Слов: {d['total_words']}")
    lines.append(f"  Уникальных слов: {d['unique_words']}")
    lines.append(f"  Лексическое разнообразие: {d['diversity']:.1f}%")
    lines.append(f"  Примерное время чтения: {d['minutes']} мин")
    lines.append(f"  Реплик с тире: {len(d['dash'])}")
    lines.append(f"  Реплик в кавычках: {len(d['quoted'])}")
    lines.append(f"  Длинных предложений: {len(d['long_sentences'])}")
    lines.append("")

    lines.append("=" * 60)
    lines.append("🔤 ТОП СЛОВ (без служебных)")
    lines.append("=" * 60)
    if d["top_words"]:
        max_count = d["top_words"][0][1]
        for word, count in d["top_words"]:
            lines.append(f"  {word:<18} {count:>5}  {bar(count, max_count)}")
    else:
        lines.append("  (не найдено)")
    lines.append("")

    lines.append("=" * 60)
    lines.append("👤 ВОЗМОЖНЫЕ ИМЕНА ПЕРСОНАЖЕЙ (эвристика)")
    lines.append("=" * 60)
    if d["names"]:
        for name, count in d["names"]:
            lines.append(f"  {name:<18} {count:>5}")
        lines.append("  ВНИМАНИЕ: сюда попадают и слова с начала предложений.")
    else:
        lines.append("  (не найдено)")
    lines.append("")

    lines.append("=" * 60)
    lines.append("💬 РЕПЛИКИ С ТИРЕ")
    lines.append("=" * 60)
    lines.extend(d["dash"] if d["dash"] else ["  (не найдено)"])
    lines.append("")

    lines.append("=" * 60)
    lines.append("💬 РЕПЛИКИ В КАВЫЧКАХ")
    lines.append("=" * 60)
    lines.extend(d["quoted"] if d["quoted"] else ["  (не найдено)"])
    lines.append("")

    lines.append("=" * 60)
    lines.append("📜 ДЛИННЫЕ ПРЕДЛОЖЕНИЯ (атмосфера)")
    lines.append("=" * 60)
    if d["long_sentences"]:
        lines.extend("• " + s for s in d["long_sentences"])
    else:
        lines.append("  (не найдено)")

    return "\n".join(lines)


def print_summary(d):
    """ПОКАЗЫВАЕТ краткую сводку в терминале"""
    print("=" * 60)
    print("📊 КРАТКАЯ СВОДКА")
    print("=" * 60)
    print(f"  Слов: {d['total_words']} | Уникальных: {d['unique_words']}")
    print(f"  Лексическое разнообразие: {d['diversity']:.1f}%")
    print(f"  Время чтения: ~{d['minutes']} мин")
    print(f"  Реплик: тире {len(d['dash'])}, кавычки {len(d['quoted'])}")
    print(f"  Длинных предложений: {len(d['long_sentences'])}")

    print("\n🔤 ТОП СЛОВ:")
    if d["top_words"]:
        max_count = d["top_words"][0][1]
        for word, count in d["top_words"][:MAX_SHOW]:
            print(f"  {word:<18} {count:>5}  {bar(count, max_count)}")

    if d["names"]:
        print("\n👤 Возможные персонажи:")
        print("  " + ", ".join(f"{n} ({c})" for n, c in d["names"][:6]))
        print("  (эвристика: слова с начала предложений тоже попадают)")


def save_report(source_filename, report_text):
    os.makedirs("reports", exist_ok=True)
    base = os.path.splitext(os.path.basename(source_filename))[0]
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    path = os.path.join("reports", f"report_{base}_{stamp}.txt")
    with open(path, "w", encoding="utf-8") as file:
        file.write(report_text)
    return path

def save_csv(source_filename, top_words):
    """Сохраняет топ слов в CSV — для Excel и других проектов"""
    os.makedirs("reports", exist_ok=True)
    base = os.path.splitext(os.path.basename(source_filename))[0]
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    path = os.path.join("reports", f"words_{base}_{stamp}.csv")

    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["Слово", "Количество"])
        writer.writerows(top_words)

    return path

def main():
    if len(sys.argv) < 2:
        show_help()
        sys.exit(0)

    filename = sys.argv[1]

    # Второй аргумент — необязательный размер топа
    top_n = TOP_N
    if len(sys.argv) > 2:
        try:
            top_n = int(sys.argv[2])
            if top_n < 1:
                raise ValueError
        except ValueError:
            print(f"⚠️ Размер топа должен быть целым числом > 0. Беру {TOP_N}.")
            top_n = TOP_N

    print(f"\n🔍 Анализируем: {filename} (топ-{top_n})\n")

    text = read_text(filename)
    if text is None:
        sys.exit(1)
    if not text.strip():
        print("⚠️ Файл пуст!")
        sys.exit(0)

    data = analyze(text, top_n)
    print_summary(data)

    report = build_report(filename, data)
    path = save_report(filename, report)
    print(f"\n✅ Полный отчёт сохранён: {path}")
    csv_path = save_csv(filename, data["top_words"])
    print(f"✅ Топ слов в CSV: {csv_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()