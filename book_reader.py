# book_reader.py
# Универсальный читатель: TXT, FB2, FB2.ZIP, EPUB
# Возвращает plain text. Ничего не анализирует — только читает.

import os
import re
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote


class BookReadError(Exception):
    """Своя ошибка чтения"""
    pass


# === TXT ===

def read_txt(path):
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            with open(path, "r", encoding=encoding) as file:
                return file.read()
        except UnicodeDecodeError:
            continue
    raise BookReadError("Не удалось подобрать кодировку. Пересохраните в UTF-8.")


# === FB2 ===

def fb2_bytes_to_text(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise BookReadError(f"Файл FB2 повреждён или это не XML: {e}")

    paragraphs = []
    for body in root.iter("{*}body"):
        if body.get("name") == "notes":
            continue
        for elem in body.iter():
            tag = elem.tag.split("}")[-1]
            if tag in ("p", "subtitle"):
                text = "".join(elem.itertext()).strip()
                if text:
                    paragraphs.append(text)

    if not paragraphs:
        raise BookReadError("В FB2 не найдено ни одного абзаца.")
    return "\n\n".join(paragraphs)


def read_fb2(path):
    with open(path, "rb") as file:
        return fb2_bytes_to_text(file.read())


def read_fb2_zip(path):
    try:
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".fb2")]
            if not names:
                raise BookReadError("В архиве нет файла .fb2")
            return fb2_bytes_to_text(archive.read(names[0]))
    except zipfile.BadZipFile:
        raise BookReadError("Файл не является корректным ZIP-архивом.")


# === HTML → текст (нужно для EPUB) ===

class _HTMLTextExtractor(HTMLParser):
    """Вытаскивает текст из XHTML, сохраняя границы абзацев"""

    BLOCK_TAGS = {"p", "div", "br", "li", "tr", "blockquote",
                  "h1", "h2", "h3", "h4", "h5", "h6"}
    SKIP_TAGS = {"script", "style"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)

    def get_text(self):
        raw = "".join(self.parts)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n")]
        return "\n".join(line for line in lines if line)


def html_to_text(html_string):
    parser = _HTMLTextExtractor()
    parser.feed(html_string)
    return parser.get_text()

# === DOCX ===

def docx_bytes_to_text(data):
    """Извлекает текст из word/document.xml (формат WordprocessingML)"""
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise BookReadError(f"document.xml повреждён или это не XML: {e}")

    paragraphs = []

    for para in root.iter("{*}p"):
        chunks = []
        for node in para.iter():
            tag = node.tag.split("}")[-1]
            if tag == "t":                    # обычный текст
                chunks.append(node.text or "")
            elif tag == "tab":                # табуляция
                chunks.append("\t")
            elif tag in ("br", "cr"):         # перенос строки
                chunks.append("\n")

        # Склеиваем БЕЗ пробелов — Word дробит абзац на куски
        text = "".join(chunks).strip()
        if text:
            paragraphs.append(text)

    if not paragraphs:
        raise BookReadError("В DOCX не найдено ни одного абзаца.")

    return "\n\n".join(paragraphs)


def read_docx(path):
    """Читает .docx / .docm (ZIP с word/document.xml)"""
    try:
        with zipfile.ZipFile(path) as archive:
            try:
                data = archive.read("word/document.xml")
            except KeyError:
                raise BookReadError(
                    "Внутри нет word/document.xml. "
                    "Возможно, это старый формат .doc — пересохраните как .docx."
                )
            return docx_bytes_to_text(data)
    except zipfile.BadZipFile:
        raise BookReadError(
            "Файл не ZIP. Старый .doc так не читается — "
            "откройте в Word и сохраните как .docx."
        )

# === EPUB ===

def read_epub(path):
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise BookReadError("EPUB не является корректным ZIP-архивом.")

    with archive:
        # 1. Находим путь к OPF через container.xml
        try:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
        except KeyError:
            raise BookReadError("В EPUB нет META-INF/container.xml — файл повреждён.")
        except ET.ParseError as e:
            raise BookReadError(f"container.xml повреждён: {e}")

        opf_path = None
        for elem in container.iter("{*}rootfile"):
            opf_path = elem.get("full-path")
            break
        if not opf_path:
            raise BookReadError("Не найден путь к OPF-манифесту.")

        # 2. Читаем манифест и порядок глав (spine)
        try:
            opf = ET.fromstring(archive.read(opf_path))
        except KeyError:
            raise BookReadError(f"В EPUB отсутствует файл {opf_path}")

        base = os.path.dirname(opf_path)
        manifest = {}
        for item in opf.iter("{*}item"):
            manifest[item.get("id")] = item.get("href")

        chapters = []
        for ref in opf.iter("{*}itemref"):
            href = manifest.get(ref.get("idref"))
            if not href:
                continue
            full_path = os.path.join(base, unquote(href)).replace("\\", "/")
            try:
                raw = archive.read(full_path)
            except KeyError:
                continue
            text = html_to_text(raw.decode("utf-8", errors="replace"))
            if text:
                chapters.append(text)

        if not chapters:
            raise BookReadError(
                "В EPUB не извлечён текст. Возможно, файл защищён DRM."
            )

        return "\n\n".join(chapters)


# === ДИСПЕТЧЕР ===

READERS = {
    ".txt": read_txt,
    ".fb2": read_fb2,
    ".zip": read_fb2_zip,
    ".epub": read_epub,
    ".docx": read_docx,
    ".docm": read_docx,
}


def read_book(path):
    if not os.path.exists(path):
        raise BookReadError(f"Файл не найден: {path}")

    extension = os.path.splitext(path)[1].lower()
    if extension not in READERS:
        supported = ", ".join(sorted(READERS))
        raise BookReadError(
            f"Формат '{extension}' пока не поддерживается. Умею: {supported}"
        )
    return READERS[extension](path)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Использование: python book_reader.py <файл_книги>")
        sys.exit(0)

    try:
        text = read_book(sys.argv[1])
        print(f"✅ Прочитано символов: {len(text)}")
        print("--- Первые 500 символов ---")
        print(text[:500])
    except BookReadError as e:
        print(f"❌ {e}")