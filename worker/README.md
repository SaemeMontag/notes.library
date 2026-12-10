# Обратная связь: Cloudflare Worker

Сайт статический, а репозиторий закрытый, поэтому посетитель не может сам создать
обращение на GitHub. Этот маленький сервер (бесплатный тариф Cloudflare Workers)
принимает сообщение из формы и создаёт в репозитории Issue с меткой `feedback`.
Токен GitHub хранится только в секретах Worker'а и на сайт не попадает.

## Как это работает

1. Посетитель заполняет форму на странице «Обратная связь».
2. Worker создаёт Issue и возвращает посетителю **номер** и **код** обращения
   (в Issue хранится только хеш кода).
3. Вы отвечаете комментарием — в админ-панели сайта (`/admin/`) или на GitHub.
   Комментарий, начинающийся с `!`, — внутренняя заметка, посетитель её не увидит.
4. Посетитель вводит номер и код на той же странице и видит ваш ответ.

## Установка (≈10 минут)

1. **Токен GitHub.** GitHub → Settings → Developer settings → Personal access tokens →
   *Fine-grained tokens* → Generate new token.
   - Repository access: *Only select repositories* → `notes.library`
   - Permissions → Repository → **Issues: Read and write** (больше ничего)
2. **Метка.** В репозитории: Issues → Labels → New label → `feedback`.
3. **Worker.** Зарегистрируйтесь на <https://dash.cloudflare.com>, затем
   *Workers & Pages → Create → Worker*, вставьте код из `feedback-worker.js`
   и нажмите Deploy. (Или из этой папки: `npx wrangler deploy`.)
4. **Переменные** (Worker → Settings → Variables and Secrets):
   - `GITHUB_TOKEN` — *Secret*, токен из шага 1
   - `GITHUB_REPO` — `SaemeMontag/notes.library`
   - `ALLOWED_ORIGIN` — адрес сайта без слэша в конце, например
     `https://saememontag.github.io` или `https://notes-library.pages.dev`
5. **Сайт.** В `mkdocs.yml` впишите адрес Worker'а:
   ```yaml
   extra:
     feedback_endpoint: "https://notes-library-feedback.<ваш-аккаунт>.workers.dev"
   ```
   и закоммитьте — после пересборки на странице «Обратная связь» появится форма.

## Защита от спама (по желанию)

Скрытое поле-ловушка уже отсекает простых ботов. Если спама станет много:
Cloudflare → Turnstile → Add site → получите *Site key* и *Secret key*.
Site key впишите в `mkdocs.yml` (`extra.turnstile_sitekey`), Secret key — в секрет
Worker'а `TURNSTILE_SECRET`.
