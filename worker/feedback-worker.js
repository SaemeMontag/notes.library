/**
 * Cloudflare Worker — приём обращений с сайта и выдача ответов.
 *
 * Посетитель сайта не имеет доступа к (закрытому) репозиторию, поэтому форма
 * отправляет обращение сюда, а Worker от имени владельца создаёт GitHub Issue
 * с меткой «feedback». Владелец отвечает комментарием (в админ-панели сайта
 * или прямо на GitHub), а посетитель видит ответ по номеру обращения и коду.
 *
 * Переменные окружения (Settings → Variables and Secrets):
 *   GITHUB_TOKEN      — секрет: fine-grained token, доступ только к репозиторию
 *                       библиотеки, права Issues: Read and write
 *   GITHUB_REPO       — «SaemeMontag/notes.library»
 *   ALLOWED_ORIGIN    — адрес сайта, например https://saememontag.github.io
 *                       (несколько адресов — через запятую)
 *   TURNSTILE_SECRET  — необязательно: секрет Cloudflare Turnstile (антиспам)
 */

const LABEL = "feedback";
const LIMITS = { message: 5000, name: 100, contact: 200, page: 300, kind: 60 };

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const allowed = (env.ALLOWED_ORIGIN || "").split(",").map((s) => s.trim()).filter(Boolean);
    const cors = {
      "Access-Control-Allow-Origin": allowed.includes(origin) ? origin : allowed[0] || "",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
    const json = (body, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
      });

    if (request.method === "OPTIONS") return new Response(null, { headers: cors });
    if (allowed.length && origin && !allowed.includes(origin)) {
      return json({ error: "Запрос с чужого сайта" }, 403);
    }

    const url = new URL(request.url);
    try {
      if (request.method === "POST" && url.pathname === "/feedback") {
        return await createTicket(request, env, json);
      }
      const m = url.pathname.match(/^\/ticket\/(\d+)$/);
      if (request.method === "GET" && m) {
        return await readTicket(m[1], url.searchParams.get("token") || "", env, json);
      }
      return json({ error: "Не найдено" }, 404);
    } catch (e) {
      console.error(e);
      return json({ error: "Сервер временно недоступен, попробуйте позже" }, 502);
    }
  },
};

async function createTicket(request, env, json) {
  let data;
  try {
    data = await request.json();
  } catch {
    return json({ error: "Некорректный запрос" }, 400);
  }
  // ловушка для ботов: скрытое поле должно остаться пустым
  if (data.website) return json({ error: "Отклонено" }, 400);

  const clean = {};
  for (const [key, max] of Object.entries(LIMITS)) {
    clean[key] = String(data[key] || "").trim().slice(0, max);
  }
  if (clean.message.length < 5) return json({ error: "Слишком короткое сообщение" }, 400);

  if (env.TURNSTILE_SECRET) {
    const ok = await verifyTurnstile(
      data["cf-turnstile-response"],
      env.TURNSTILE_SECRET,
      request.headers.get("CF-Connecting-IP"),
    );
    if (!ok) return json({ error: "Проверка на робота не пройдена, обновите страницу" }, 400);
  }

  const token = randomToken();
  const hash = await sha256(token);
  const title = `[${clean.kind || "Обращение"}] ${clean.message.replace(/\s+/g, " ").slice(0, 60)}`;
  const body = [
    `<!-- ticket-hash: ${hash} -->`,
    `**Тип:** ${inline(clean.kind) || "—"}`,
    `**Страница:** ${inline(clean.page) || "—"}`,
    `**Имя:** ${inline(clean.name) || "—"}`,
    `**Контакт:** ${inline(clean.contact) || "—"}`,
    "",
    "**Сообщение:**",
    fenced(clean.message),
    "",
    "_Ответьте комментарием — посетитель увидит его на странице «Обратная связь» по номеру и коду обращения._",
  ].join("\n");

  const issue = await gh(env, `/issues`, {
    method: "POST",
    body: JSON.stringify({ title, body, labels: [LABEL] }),
  });
  return json({ id: issue.number, token }, 201);
}

async function readTicket(id, token, env, json) {
  if (!token) return json({ error: "Нужен код обращения" }, 400);
  let issue;
  try {
    issue = await gh(env, `/issues/${id}`);
  } catch {
    return json({ error: "Обращение не найдено" }, 404);
  }
  const firstLine = (issue.body || "").split("\n", 1)[0];
  const m = firstLine.match(/^<!-- ticket-hash: ([0-9a-f]{64}) -->$/);
  const isFeedback = (issue.labels || []).some((l) => (l.name || l) === LABEL);
  if (!m || !isFeedback || !timingSafeEqual(m[1], await sha256(token))) {
    return json({ error: "Неверный номер или код" }, 404);
  }
  const comments = issue.comments ? await gh(env, `/issues/${id}/comments?per_page=100`) : [];
  return json({
    id: issue.number,
    state: issue.state,
    created_at: issue.created_at,
    // Комментарии к обращению оставляет только владелец (у посетителей нет доступа
    // к репозиторию), поэтому все они — ответы. Внутренние заметки можно
    // пометить, начав комментарий с «!» — они не показываются посетителю.
    replies: comments
      .filter((c) => !c.body.trimStart().startsWith("!"))
      .map((c) => ({ body: c.body, created_at: c.created_at })),
  });
}

// ---------------------------------------------------------------- helpers

async function gh(env, path, init = {}) {
  const res = await fetch(`https://api.github.com/repos/${env.GITHUB_REPO}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "notes-library-feedback",
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error(`GitHub ${res.status}: ${await res.text()}`);
  return res.json();
}

async function verifyTurnstile(response, secret, ip) {
  if (!response) return false;
  const form = new FormData();
  form.append("secret", secret);
  form.append("response", response);
  if (ip) form.append("remoteip", ip);
  const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
    method: "POST",
    body: form,
  });
  const j = await r.json();
  return j.success === true;
}

function randomToken() {
  const bytes = crypto.getRandomValues(new Uint8Array(6));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function sha256(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
}

function timingSafeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

// Однострочные поля: убираем переводы строк и экранируем разметку и @упоминания
function inline(text) {
  return text.replace(/\s+/g, " ").replace(/([\\`*_{}\[\]<>()#+!|~])/g, "\\$1").replace(/@/g, "@\u200b");
}

// Сообщение кладём в блок кода, чтобы GitHub не обрабатывал разметку и @упоминания
function fenced(text) {
  const longest = Math.max(2, ...(text.match(/~+/g) || []).map((s) => s.length));
  const fence = "~".repeat(longest + 1);
  return `${fence}text\n${text}\n${fence}`;
}
