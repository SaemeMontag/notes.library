"""
Хук MkDocs для библиотеки конспектов.

Что он делает при каждой сборке сайта:
1. Берёт названия разделов (курс, семестр, предмет, тема) из файла index.md
   внутри папки (поле `title` во front matter или первый заголовок «# …»),
   а не из имени папки. Поэтому папки можно называть латиницей.
2. Упорядочивает меню: сначала по полю `nav_order`, затем по имени файла/папки.
3. Подставляет вместо метки <!-- oglavlenie --> список вложенных разделов
   (так страницы семестров и предметов сами показывают, что в них есть).
4. Генерирует страницу «Каталог тем» со всеми конспектами и фильтром.

Никаких дополнительных пакетов не нужно — только mkdocs и mkdocs-material.
"""

from __future__ import annotations

import html
import posixpath
import re

from mkdocs.structure.files import File
from mkdocs.structure.nav import (
    Section,
    _add_parent_links,
    _add_previous_and_next_links,
    _get_by_type,
)
from mkdocs.structure.pages import Page
from mkdocs.utils import get_relative_url
from mkdocs.utils.meta import get_data

TOC_MARKER = "<!-- oglavlenie -->"
CATALOG_URI = "katalog.md"
COURSE_RE = re.compile(r"^kurs-(\d+)$")
SEMESTER_RE = re.compile(r"^semestr-(\d+)$")

TEACHERS_DIR = "prepodavateli"
GROUPS_DIR = "gruppy"
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
TRANSLIT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                    ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p",
                     "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))

_meta_cache: dict[str, tuple[dict, str | None]] = {}
_notes: list[dict] = []
_note_by_src: dict[str, dict] = {}
_index_sections: dict[str, Section] = {}
_root_items: list = []


# ---------------------------------------------------------------- утилиты


def _read_meta(file: File) -> tuple[dict, str | None]:
    """Возвращает (front matter, первый заголовок H1) для md-файла."""
    if file.src_uri in _meta_cache:
        return _meta_cache[file.src_uri]
    try:
        text = file.content_string
    except Exception:  # noqa: BLE001
        text = ""
    body, meta = get_data(text)
    h1 = None
    for line in body.splitlines():
        m = re.match(r"^#\s+(.+?)\s*#*\s*$", line)
        if m:
            h1 = m.group(1).strip()
            break
    _meta_cache[file.src_uri] = (meta or {}, h1)
    return _meta_cache[file.src_uri]


def _pretty(name: str) -> str:
    name = re.sub(r"\.md$", "", name)
    name = re.sub(r"^\d+[-_. ]*", "", name) or name
    name = name.replace("-", " ").replace("_", " ").strip()
    return name[:1].upper() + name[1:]


def _file_title(file: File) -> str:
    meta, h1 = _read_meta(file)
    title = meta.get("title") or h1
    if title:
        return str(title)
    parts = file.src_uri.split("/")
    return _pretty(parts[-2] if parts[-1] == "index.md" and len(parts) > 1 else parts[-1])


def _order(meta: dict) -> float:
    try:
        return float(meta.get("nav_order", 1000))
    except (TypeError, ValueError):
        return 1000.0


def _plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def _slug(text: str) -> str:
    out = "".join(TRANSLIT.get(ch, ch) for ch in str(text).lower())
    return re.sub(r"[^a-z0-9]+", "-", out).strip("-") or "bez-imeni"


def _as_list(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()]


def _date_key(value) -> str:
    """ISO-строка для сортировки; принимает date, '2026-12-10' или '10.12.2026'."""
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()[:10]
    text = str(value).strip()
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{2}|\d{4})", text)
    if m:
        d, mth, y = m.groups()
        y = "20" + y if len(y) == 2 else y
        return f"{y}-{int(mth):02d}-{int(d):02d}"
    return text


def _date_human(value) -> str:
    iso = _date_key(value)
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso)
    if not m:
        return iso
    y, mth, d = m.groups()
    return f"{int(d)} {MONTHS[int(mth) - 1]} {y}"


def _is_note(src_uri: str) -> bool:
    """Конспект = любой md-файл глубже папки предмета (kurs/semestr/predmet/...)."""
    parts = src_uri.split("/")
    if len(parts) < 4 or not COURSE_RE.match(parts[0]) or not SEMESTER_RE.match(parts[1]):
        return False
    # index.md самой папки предмета — это описание предмета, а не конспект
    return not (len(parts) == 4 and parts[3] == "index.md")


# ---------------------------------------------------------------- навигация


def _section_index(section: Section) -> Page | None:
    """index.md, лежащий прямо в папке раздела (MkDocs кладёт его в children)."""
    for child in section.children:
        if isinstance(child, Page) and posixpath.basename(child.file.src_uri) == "index.md":
            return child
    return None


def _sort_key(item) -> tuple:
    if isinstance(item, Page):
        meta, _ = _read_meta(item.file)
        is_index = item.file.src_uri.endswith("index.md")
        return (0 if is_index else 1, _order(meta), item.file.src_uri)
    if isinstance(item, Section):
        idx = _section_index(item)
        meta = _read_meta(idx.file)[0] if idx else {}
        first = _first_page(item)
        return (1, _order(meta), first.file.src_uri if first else item.title)
    return (2, 1000, str(getattr(item, "title", "")))


def _first_page(section: Section) -> Page | None:
    for child in section.children:
        if isinstance(child, Page):
            return child
        if isinstance(child, Section):
            page = _first_page(child)
            if page:
                return page
    return None


def _process(items: list) -> None:
    items.sort(key=_sort_key)
    for item in items:
        if isinstance(item, Section):
            _process(item.children)
            idx = _section_index(item)
            if idx:
                item.title = _file_title(idx.file)
                _index_sections[idx.file.src_uri] = item
            else:
                # Папка темы без index.md: берём поле «tema» любого конспекта в ней
                pages = [c for c in item.children if isinstance(c, Page)]
                temas = [_read_meta(p.file)[0].get("tema") for p in pages]
                tema = next((t for t in temas if t), None)
                item.title = str(tema) if tema else _pretty(item.title)


def _is_people_item(item) -> bool:
    first = _first_page(item) if isinstance(item, Section) else item
    src = first.file.src_uri if isinstance(first, Page) else ""
    return src.startswith((TEACHERS_DIR + "/", GROUPS_DIR + "/"))


def on_nav(nav, config, files):
    _index_sections.clear()
    removed = [i for i in nav.items if _is_people_item(i)]
    nav.items = [i for i in nav.items if not _is_people_item(i)]
    for page in _get_by_type(removed, Page):  # служебные страницы — вне меню и без «Назад/Далее»
        page.parent = None
        page.previous_page = page.next_page = None
    _process(nav.items)
    global _root_items
    _root_items = nav.items
    # после пересортировки нужно заново связать «предыдущая/следующая страница»
    pages = _get_by_type(nav.items, Page)
    nav.pages = pages
    _add_previous_and_next_links(pages)
    _add_parent_links(nav.items)
    return nav


# ---------------------------------------------------------------- оглавления


def _count_notes(item) -> int:
    if isinstance(item, Page):
        return 1 if _is_note(item.file.src_uri) else 0
    return sum(_count_notes(c) for c in item.children)


def _toc_lines(children: list, current: Page) -> list[str]:
    here = posixpath.dirname(current.file.src_uri)
    lines = []
    for child in children:
        if child is current:
            continue
        if isinstance(child, Section):
            target = _section_index(child) or _first_page(child)
            if not target:
                continue
            n = _count_notes(child)
            suffix = f" — {n} {_plural(n, 'конспект', 'конспекта', 'конспектов')}" if n else ""
            note = _note_by_src.get(target.file.src_uri)
            if note and n == 1 and note["date"]:
                suffix = f" — {_date_human(note['date'])}"
            link = posixpath.relpath(target.file.src_uri, here or ".")
            lines.append(f"- [{child.title}]({link}){suffix}")
        elif isinstance(child, Page):
            if child.file.src_uri == CATALOG_URI or not child.file.src_uri.endswith(".md"):
                continue
            link = posixpath.relpath(child.file.src_uri, here or ".")
            lines.append(f"- [{_file_title(child.file)}]({link})")
    return lines


def _meta_block(note: dict, page_src: str) -> str:
    here = posixpath.dirname(page_src)

    def link(folder, name, label=None):
        target = posixpath.relpath(f"{folder}/{_slug(name)}.md", here)
        return f"[{label or name}]({target})"

    parts = []
    if note["date"]:
        parts.append(f"**Дата:** {_date_human(note['date'])}")
    if note["teachers"]:
        label = "Преподаватель" if len(note["teachers"]) == 1 else "Преподаватели"
        parts.append(f"**{label}:** " + ", ".join(link(TEACHERS_DIR, t) for t in note["teachers"]))
    if note["groups"]:
        label = "Группа" if len(note["groups"]) == 1 else "Группы"
        parts.append(f"**{label}:** " + ", ".join(link(GROUPS_DIR, g) for g in note["groups"]))
    if note["pdf"]:
        parts.append(f"[Скачать PDF]({note['pdf']})")
    if not parts:
        return ""
    return '<div class="note-meta" markdown>\n\n' + " · ".join(parts) + "\n\n</div>\n"


def on_page_markdown(markdown, page, config, files):
    note = _note_by_src.get(page.file.src_uri)
    if note:
        block = _meta_block(note, page.file.src_uri)
        m = re.search(r"^# .+$", markdown, flags=re.M)
        if block and m:
            markdown = markdown[: m.end()] + "\n\n" + block + markdown[m.end():]
        elif block:
            markdown = block + "\n" + markdown
    if TOC_MARKER not in markdown:
        return markdown
    if page.file.src_uri == "index.md":
        children = [c for c in _root_items if isinstance(c, Section)]
    else:
        section = _index_sections.get(page.file.src_uri)
        children = section.children if section else []
    lines = _toc_lines(children, page)
    if not lines:
        lines = ["*Пока здесь нет конспектов — они появятся по мере пополнения библиотеки.*"]
    return markdown.replace(TOC_MARKER, "\n".join(lines))


# ---------------------------------------------------------------- каталог


def _dir_title(files, dir_uri: str) -> str:
    f = files.get_file_from_path(f"{dir_uri}/index.md")
    return _file_title(f) if f else _pretty(posixpath.basename(dir_uri))


def _topic_title(files, topic_dir: str, fallback: str) -> str:
    idx = files.get_file_from_path(f"{topic_dir}/index.md")
    if idx:
        return _file_title(idx)
    for f in sorted(files.documentation_pages(), key=lambda x: x.src_uri):
        if posixpath.dirname(f.src_uri) == topic_dir:
            tema = _read_meta(f)[0].get("tema")
            if tema:
                return str(tema)
    return fallback


def _collect_notes(files) -> None:
    _notes.clear()
    _note_by_src.clear()
    for f in files.documentation_pages():
        if not _is_note(f.src_uri):
            continue
        parts = f.src_uri.split("/")
        meta, _ = _read_meta(f)
        note_title = _file_title(f)
        if len(parts) == 4:  # конспект лежит прямо в папке предмета
            topic = str(meta.get("tema") or note_title)
        else:
            topic = _topic_title(files, "/".join(parts[:4]), note_title)
        note = {
            "file": f,
            "src": f.src_uri,
            "course": int(COURSE_RE.match(parts[0]).group(1)),
            "semester": int(SEMESTER_RE.match(parts[1]).group(1)),
            "subject": _dir_title(files, "/".join(parts[:3])),
            "topic": topic,
            "part": "" if note_title == topic else note_title,
            "title": note_title,
            "tags": _as_list(meta.get("tags")),
            "date": meta.get("data"),
            "teachers": _as_list(meta.get("prepodavatel")),
            "groups": _as_list(meta.get("gruppa")),
            "pdf": str(meta.get("pdf") or ""),
        }
        _notes.append(note)
        _note_by_src[f.src_uri] = note


def _people_pages(files, config, key: str, folder: str) -> None:
    """Страницы «все конспекты преподавателя» и «все конспекты группы»."""
    is_teacher = key == "teachers"
    people: dict[str, dict] = {}
    for n in _notes:
        for name in n[key]:
            people.setdefault(_slug(name), {"name": name, "notes": []})["notes"].append(n)

    title = "Преподаватели" if is_teacher else "Группы"
    idx = ["---", f"title: {title}", "---", "", f"# {title}", ""]
    if people:
        idx.append("Нажмите на " + ("фамилию" if is_teacher else "номер группы") +
                   ", чтобы увидеть все " + ("конспекты по занятиям преподавателя." if is_teacher
                                             else "конспекты группы."))
        idx.append("")
        for slug, p in sorted(people.items(), key=lambda kv: kv[1]["name"].lower()):
            n = len(p["notes"])
            label = p["name"] if is_teacher else f"Группа {p['name']}"
            idx.append(f"- [{label}]({slug}.md) — {n} {_plural(n, 'конспект', 'конспекта', 'конспектов')}")
    else:
        idx.append("*Пока нет конспектов с указанием " + ("преподавателя." if is_teacher else "группы."))
    files.append(File.generated(config, f"{folder}/index.md", content="\n".join(idx) + "\n"))

    other_key, other_folder = ("groups", GROUPS_DIR) if is_teacher else ("teachers", TEACHERS_DIR)
    for slug, p in people.items():
        heading = p["name"] if is_teacher else f"Группа {p['name']}"
        n = len(p["notes"])
        lines = ["---", f'title: "{heading}"', "---", "", f"# {heading}", "",
                 ("Преподаватель" if is_teacher else "Учебная группа") +
                 f" · {n} {_plural(n, 'конспект', 'конспекта', 'конспектов')} · "
                 f"[все {'преподаватели' if is_teacher else 'группы'}](index.md)", ""]
        notes = sorted(p["notes"], key=lambda x: (x["course"], x["semester"], x["subject"].lower(),
                                                   _date_key(x["date"]), x["src"]))
        current = None
        for note in notes:
            head = (note["course"], note["semester"], note["subject"])
            if head != current:
                current = head
                lines += ["", f"## {note['subject']}", "",
                          f"<small>{note['course']} курс · {note['semester']} семестр</small>", ""]
            link = posixpath.relpath(note["src"], folder)
            label = note["topic"] + (f". {note['part']}" if note["part"] else "")
            extra = []
            if note["date"]:
                extra.append(_date_human(note["date"]))
            others = note[other_key]
            if others:
                if is_teacher:
                    extra.append("гр. " + ", ".join(f"[{g}](../{other_folder}/{_slug(g)}.md)" for g in others))
                else:
                    extra.append(", ".join(f"[{t}](../{other_folder}/{_slug(t)}.md)" for t in others))
            lines.append(f"- [{label}]({link})" + (" — " + " · ".join(extra) if extra else ""))
        files.append(File.generated(config, f"{folder}/{slug}.md", content="\n".join(lines) + "\n"))


def on_files(files, config):
    _meta_cache.clear()
    _collect_notes(files)
    _people_pages(files, config, "teachers", TEACHERS_DIR)
    _people_pages(files, config, "groups", GROUPS_DIR)
    rows = [(n["course"], n["semester"], n["subject"], n["topic"], n["part"], n["file"], n["tags"], n)
            for n in _notes]

    rows.sort(key=lambda r: (r[0], r[1], r[2].lower(), r[5].src_uri))
    catalog_url = "katalog/" if config.use_directory_urls else "katalog.html"

    out = [
        "---",
        "title: Каталог тем",
        "nav_order: 50",
        "search:",
        "  exclude: true",
        "---",
        "",
        "# Каталог тем",
        "",
        "Все конспекты библиотеки в одной таблице. Начните вводить название темы, "
        "предмета, тег, фамилию преподавателя или номер группы — список отфильтруется. Для поиска **по тексту** конспектов "
        "используйте строку поиска в шапке сайта.",
        "",
        '<div class="katalog-filters">',
        '<input type="search" id="katalog-q" placeholder="Тема, предмет, преподаватель, группа…" autocomplete="off">',
        '<select id="katalog-kurs"><option value="">Все курсы</option>'
        + "".join(f'<option value="{k}">{k} курс</option>' for k in range(1, 5))
        + "</select>",
        '<select id="katalog-sem"><option value="">Оба семестра</option>'
        '<option value="1">1 семестр</option><option value="2">2 семестр</option></select>',
        "</div>",
        "",
        f'<p class="katalog-count" id="katalog-count">Всего конспектов: {len(rows)}</p>',
        "",
    ]
    if rows:
        out += [
            '<table class="katalog" id="katalog">',
            "<thead><tr><th>Курс</th><th>Сем.</th><th>Предмет</th><th>Тема</th></tr></thead>",
            "<tbody>",
        ]
        def people_link(folder, name, label):
            target = files.get_file_from_path(f"{folder}/{_slug(name)}.md")
            href = get_relative_url(target.url, catalog_url) if target else "#"
            return f'<a href="{href}">{html.escape(label)}</a>'

        for course, semester, subject, topic, part, f, tags, note in rows:
            href = get_relative_url(f.url, catalog_url)
            label = html.escape(topic) + (f" <small>· {html.escape(part)}</small>" if part else "")
            tag_html = "".join(f'<span class="katalog-tag">{html.escape(t)}</span>' for t in tags)
            info = [people_link(TEACHERS_DIR, t, t) for t in note["teachers"]]
            info += [people_link(GROUPS_DIR, g, f"гр. {g}") for g in note["groups"]]
            if note["date"]:
                info.append(html.escape(_date_human(note["date"])))
            if info:
                tag_html += '<br><small class="katalog-info">' + " · ".join(info) + "</small>"
            haystack = " ".join([subject, topic, part, *tags, *note["teachers"],
                                 *[f"группа {g}" for g in note["groups"]]]).lower()
            out.append(
                f'<tr data-kurs="{course}" data-sem="{semester}" data-q="{html.escape(haystack)}">'
                f"<td>{course}</td><td>{semester}</td><td>{html.escape(subject)}</td>"
                f'<td><a href="{href}">{label}</a>{tag_html}</td></tr>'
            )
        out += ["</tbody>", "</table>", ""]
        out.append('<p class="katalog-empty" id="katalog-empty" hidden>Ничего не найдено.</p>')
    else:
        out.append("*Конспектов пока нет — они появятся по мере пополнения библиотеки.*")
    out.append('<script src="../assets/js/katalog.js"></script>' if config.use_directory_urls
               else '<script src="assets/js/katalog.js"></script>')

    files.append(File.generated(config, CATALOG_URI, content="\n".join(out) + "\n"))
    return files
