(function () {
  var site = window.SITE || {};

  // маленький помощник, чтобы не собирать html строками
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function phoneHref(phone) {
    return "tel:" + String(phone || "").replace(/[^\d+]/g, "");
  }

  function renderHero() {
    document.title = site.name + " - " + site.title;
    document.getElementById("name").textContent = site.name;
    document.getElementById("title").textContent = site.title;
    document.getElementById("city").textContent = site.city;

    var buttons = document.getElementById("hero-buttons");
    var call = el("a", "btn btn--main", "Позвонить");
    call.href = phoneHref(site.phone);
    buttons.appendChild(call);

    if (site.telegram) {
      var tg = el("a", "btn", "Написать в Telegram");
      tg.href = "https://t.me/" + site.telegram;
      buttons.appendChild(tg);
    }
  }

  function renderAbout() {
    document.getElementById("about-text").textContent = site.about;
  }

  function renderContacts() {
    var box = document.getElementById("contacts-list");
    box.appendChild(el("p", null, "Телефон: " + site.phone));
    if (site.hours) box.appendChild(el("p", null, "Работаю: " + site.hours));
  }

  renderHero();
  renderAbout();
  renderContacts();
})();
