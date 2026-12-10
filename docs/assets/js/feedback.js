(function () {
  function meta(name) {
    var el = document.querySelector('meta[name="' + name + '"]');
    return el ? el.getAttribute("content").trim() : "";
  }
  var endpoint = meta("feedback-endpoint").replace(/\/+$/, "");
  var sitekey = meta("turnstile-sitekey");
  var email = meta("contact-email");
  var telegram = meta("contact-telegram").replace(/^@/, "");

  var form = document.getElementById("fb-form");
  var statusEl = document.getElementById("fb-status");
  var ticketEl = document.getElementById("fb-ticket");
  var checkSec = document.getElementById("fb-check");
  var checkForm = document.getElementById("fb-check-form");
  var answerEl = document.getElementById("fb-answer");
  var contactsEl = document.getElementById("fb-contacts");
  if (!form) return;

  // ---- контакты (показываются всегда, если заданы в mkdocs.yml)
  var links = [];
  if (email) links.push('E-mail: <a href="mailto:' + encodeURI(email) + '">' + esc(email) + "</a>");
  if (telegram) links.push('Telegram: <a href="https://t.me/' + encodeURIComponent(telegram) +
                           '" target="_blank" rel="noopener">@' + esc(telegram) + "</a>");
  if (links.length) contactsEl.innerHTML = "<h2>Контакты</h2><p>" + links.join("<br>") + "</p>";

  if (!endpoint) {
    if (!links.length) contactsEl.innerHTML =
      "<p><em>Форма обратной связи ещё не подключена.</em></p>";
    return;
  }
  form.hidden = false;
  checkSec.hidden = false;

  if (sitekey) {
    var box = document.getElementById("fb-turnstile");
    box.className = "cf-turnstile";
    box.setAttribute("data-sitekey", sitekey);
    var s = document.createElement("script");
    s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js";
    s.async = true;
    document.head.appendChild(s);
  }

  function esc(t) {
    return String(t).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function setStatus(text, isError) {
    statusEl.textContent = text;
    statusEl.className = "fb-status" + (isError ? " error" : "");
  }
  function remember(id, token) {
    try {
      var list = JSON.parse(localStorage.getItem("fb-tickets") || "[]");
      list.unshift({ id: id, token: token, at: Date.now() });
      localStorage.setItem("fb-tickets", JSON.stringify(list.slice(0, 20)));
    } catch (e) { /* хранилище может быть недоступно — не страшно */ }
  }

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var data = Object.fromEntries(new FormData(form).entries());
    if (!data.message || data.message.trim().length < 5) {
      setStatus("Напишите, пожалуйста, сообщение.", true);
      return;
    }
    data["cf-turnstile-response"] = data["cf-turnstile-response"] || "";
    var btn = form.querySelector("button[type=submit]");
    btn.disabled = true;
    setStatus("Отправляем…");
    fetch(endpoint + "/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok) throw new Error(res.j.error || "Ошибка отправки");
        remember(res.j.id, res.j.token);
        form.reset();
        form.hidden = true;
        ticketEl.hidden = false;
        ticketEl.innerHTML =
          "<strong>Спасибо! Обращение отправлено.</strong><br>" +
          "Номер: <code>" + esc(res.j.id) + "</code> · код: <code>" + esc(res.j.token) + "</code><br>" +
          "<small>Сохраните номер и код — по ним можно посмотреть ответ ниже. " +
          "В этом браузере они запомнены автоматически.</small>";
        checkForm.id.value = res.j.id;
        checkForm.token.value = res.j.token;
      })
      .catch(function (e) { setStatus(e.message, true); })
      .finally(function () { btn.disabled = false; });
  });

  checkForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var id = checkForm.id.value.trim();
    var token = checkForm.token.value.trim();
    answerEl.textContent = "Загружаем…";
    fetch(endpoint + "/ticket/" + encodeURIComponent(id) + "?token=" + encodeURIComponent(token))
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok) throw new Error(res.j.error || "Не удалось получить обращение");
        var t = res.j;
        var html = "<p>Обращение №" + esc(t.id) + " — " +
          (t.state === "closed" ? "закрыто" : "открыто") + "</p>";
        if (!t.replies.length) html += "<p><em>Ответа пока нет.</em></p>";
        t.replies.forEach(function (r) {
          html += '<div class="fb-reply"><small>' + new Date(r.created_at).toLocaleString("ru-RU") +
                  '</small><div style="white-space:pre-wrap">' + esc(r.body) + "</div></div>";
        });
        answerEl.innerHTML = html;
      })
      .catch(function (e) { answerEl.textContent = e.message; });
  });

  // подставить последнее обращение из этого браузера
  try {
    var last = JSON.parse(localStorage.getItem("fb-tickets") || "[]")[0];
    if (last) { checkForm.id.value = last.id; checkForm.token.value = last.token; }
  } catch (e) { /* нет доступа к хранилищу */ }
})();
