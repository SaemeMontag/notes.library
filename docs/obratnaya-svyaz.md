---
title: Обратная связь
nav_order: 60
search:
  exclude: true
---

# Обратная связь

Нашли опечатку или ошибку в конспекте, не хватает темы, есть предложение? Напишите —
обращение получит только владелец библиотеки.

<div id="fb-root">

<form id="fb-form" class="fb-form" hidden>
  <label>Тема обращения
    <select name="kind">
      <option>Ошибка в конспекте</option>
      <option>Предложение по новой теме</option>
      <option>Вопрос</option>
      <option>Другое</option>
    </select>
  </label>
  <label>Страница или конспект (необязательно)
    <input name="page" type="text" maxlength="300" placeholder="Например: 1 курс · Матанализ · Пределы">
  </label>
  <label>Сообщение
    <textarea name="message" rows="7" maxlength="5000" required></textarea>
  </label>
  <label>Как к вам обращаться (необязательно)
    <input name="name" type="text" maxlength="100">
  </label>
  <label>Контакт для ответа — e-mail или Telegram (необязательно)
    <input name="contact" type="text" maxlength="200">
  </label>
  <!-- ловушка для спам-ботов: людям это поле не видно -->
  <input class="fb-hp" name="website" type="text" tabindex="-1" autocomplete="off">
  <div id="fb-turnstile"></div>
  <button type="submit" class="md-button md-button--primary">Отправить</button>
  <p id="fb-status" class="fb-status" role="status"></p>
</form>

<div id="fb-ticket" class="fb-ticket" hidden></div>

<section id="fb-check" class="fb-check" hidden>
  <h2>Проверить ответ на обращение</h2>
  <p>Ответ владельца появится здесь же. Введите номер обращения и код, которые вы получили после отправки.</p>
  <form id="fb-check-form">
    <input name="id" type="text" inputmode="numeric" placeholder="Номер" required>
    <input name="token" type="text" placeholder="Код" required>
    <button type="submit" class="md-button">Проверить</button>
  </form>
  <div id="fb-answer"></div>
</section>

<div id="fb-contacts" class="fb-contacts"></div>

</div>

<script src="../assets/js/feedback.js"></script>
