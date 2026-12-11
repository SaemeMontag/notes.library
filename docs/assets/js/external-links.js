// Внешние ссылки (на другие сайты) открываются в новой вкладке.
(function () {
  document.querySelectorAll("a[href]").forEach(function (a) {
    var url;
    try { url = new URL(a.getAttribute("href"), location.href); } catch (e) { return; }
    if (!/^https?:$/.test(url.protocol) || url.host === location.host) return;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  });
})();
