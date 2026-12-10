(function () {
  var table = document.getElementById("katalog");
  if (!table) return;
  var q = document.getElementById("katalog-q");
  var kurs = document.getElementById("katalog-kurs");
  var sem = document.getElementById("katalog-sem");
  var count = document.getElementById("katalog-count");
  var empty = document.getElementById("katalog-empty");
  var rows = Array.prototype.slice.call(table.tBodies[0].rows);
  var total = rows.length;

  // ?q=… в адресе сразу заполняет фильтр (можно делиться ссылкой)
  var params = new URLSearchParams(location.search);
  if (params.get("q")) q.value = params.get("q");
  if (params.get("kurs")) kurs.value = params.get("kurs");

  function apply() {
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    var shown = 0;
    rows.forEach(function (tr) {
      var ok = (!kurs.value || tr.dataset.kurs === kurs.value) &&
               (!sem.value || tr.dataset.sem === sem.value) &&
               words.every(function (w) { return tr.dataset.q.indexOf(w) !== -1; });
      tr.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown === total ? "Всего конспектов: " + total
                                        : "Найдено: " + shown + " из " + total;
    empty.hidden = shown !== 0;
    table.hidden = shown === 0;
  }
  [q, kurs, sem].forEach(function (el) { el.addEventListener("input", apply); });
  apply();
})();
