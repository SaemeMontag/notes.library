# Библиотека конспектов

Сайт-библиотека конспектов с 1 по 4 курс на [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).
Сайт пересобирается автоматически после каждого коммита в ветку `main`.

## Структура репозитория

```
docs/                     ← ВСЁ, что здесь, публикуется на сайте
├── index.md              главная
├── kurs-1 … kurs-4/      курсы
│   └── semestr-1, semestr-2/   семестры
│       └── <predmet>/          предмет (появляется с первым конспектом)
│           └── <01-tema>/      тема
│               └── index.md    конспект
├── obratnaya-svyaz.md    страница обратной связи
├── admin/                панель владельца (без ключа GitHub ничего не показывает)
└── assets/               стили и скрипты
rules/                    ← правила и шаблоны конспектов (НЕ публикуются)
hooks/library.py          меню, оглавления разделов и «Каталог тем»
overrides/                дополнения к теме оформления
worker/                   сервер для формы обратной связи (Cloudflare Worker)
.github/workflows/        автоматическая сборка и публикация
mkdocs.yml                настройки сайта
```

## Как добавить конспект

1. Прочитайте [rules/RULES.md](rules/RULES.md).
2. Если предмета ещё нет — создайте папку `docs/kurs-N/semestr-M/<predmet>/`
   и положите в неё `index.md` по шаблону `rules/shablony/predmet.md`.
3. Создайте папку темы `01-…` и файл `index.md` по шаблону `rules/shablony/konspekt.md`.
4. Закоммитьте в `main`. Через 1–2 минуты конспект появится на сайте, в меню,
   в оглавлении предмета, в «Каталоге тем» и в поиске.

Добавлять файлы можно прямо в веб-интерфейсе GitHub: *Add file → Create new file*,
а в поле имени написать путь с папками, например
`docs/kurs-1/semestr-1/matanaliz/01-predely/index.md` — папки создадутся сами.

## Поиск

- **По тексту** — встроенный поиск Material (по заголовкам и содержимому, с учётом
  русских словоформ, с подсветкой совпадений).
- **По теме** — страница «Каталог тем»: таблица всех конспектов с фильтром по теме,
  предмету, тегам, курсу и семестру. Генерируется при каждой сборке.

## Публикация

### Вариант А. GitHub Pages
Settings → Pages → Source: **GitHub Actions**. Дальше всё делает
`.github/workflows/deploy.yml`. Для закрытого репозитория нужен платный план (GitHub Pro и выше).

### Вариант Б. Cloudflare Pages (бесплатно и для закрытого репозитория)
Cloudflare → Workers & Pages → Create → Pages → Connect to Git → выберите репозиторий.
- Build command: `pip install -r requirements.txt && mkdocs build`
- Build output directory: `site`
- Переменная окружения `PYTHON_VERSION` = `3.12`

Cloudflare сам пересобирает сайт после каждого коммита. В этом случае workflow
GitHub Pages можно удалить или отключить (Actions → workflow → Disable).

## Обратная связь и панель владельца

- Форма на сайте отправляет обращение в Cloudflare Worker, который создаёт Issue
  с меткой `feedback`. Настройка — [worker/README.md](worker/README.md).
  Пока Worker не настроен, на странице показываются только контакты из `mkdocs.yml`
  (`extra.contact_email`, `extra.contact_telegram`).
- Панель владельца — `https://<адрес сайта>/admin/`. Вход по fine-grained токену GitHub
  с правами *Issues: Read and write* и *Contents: Read and write* на этот репозиторий.
  Там можно читать обращения и отвечать на них, а также редактировать файлы из `rules/`.

## Проверка на своём компьютере

```bash
pip install -r requirements.txt
mkdocs serve          # сайт на http://127.0.0.1:8000, обновляется при сохранении
```

> Версия MkDocs закреплена на 1.6.x: будущая MkDocs 2.0 несовместима с темой Material.
