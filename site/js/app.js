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

  function applyColor() {
    if (site.color) document.documentElement.style.setProperty("--accent", site.color);
  }

  function renderHero() {
    document.title = site.name + " - " + site.title;
    var meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute("content", site.title + ", " + site.city + ". " + (site.about || ""));
    document.getElementById("name").textContent = site.name;
    document.getElementById("title").textContent = site.title;
    document.getElementById("city").textContent = site.city;

    var buttons = document.getElementById("hero-buttons");
    var call = el("a", "btn btn--main", "Позвонить");
    call.href = phoneHref(site.phone);
    buttons.appendChild(call);

    if (site.telegram) {
      var tg = el("a", "btn", "Написать в Telegram");
      tg.href = telegramHref();
      buttons.appendChild(tg);
    }
    if (site.whatsapp) {
      var wa = el("a", "btn", "WhatsApp");
      wa.href = whatsappHref();
      buttons.appendChild(wa);
    }
  }

  function telegramHref() {
    return "https://t.me/" + String(site.telegram).replace(/^@/, "");
  }

  function whatsappHref() {
    return "https://wa.me/" + String(site.whatsapp).replace(/\D/g, "");
  }

  // панель снизу экрана на телефоне, чтобы позвонить можно было из любого места страницы
  function renderBottomBar() {
    var bar = document.getElementById("bottom-bar");
    var call = el("a", "bar__btn bar__btn--main", "Позвонить");
    call.href = phoneHref(site.phone);
    bar.appendChild(call);
    if (site.telegram) {
      var tg = el("a", "bar__btn", "Telegram");
      tg.href = telegramHref();
      bar.appendChild(tg);
    }
    if (site.whatsapp) {
      var wa = el("a", "bar__btn", "WhatsApp");
      wa.href = whatsappHref();
      bar.appendChild(wa);
    }
  }

  function renderAbout() {
    if (!site.about) {
      document.getElementById("about").hidden = true;
      return;
    }
    document.getElementById("about-text").textContent = site.about;
  }

  function renderServices() {
    var list = document.getElementById("services-list");
    if (!(site.services || []).length) {
      document.getElementById("services").hidden = true;
      return;
    }
    (site.services || []).forEach(function (item) {
      var row = el("li", "service card");
      var head = el("div", "service__head");
      head.appendChild(el("span", "service__name", item.name));
      if (item.price) head.appendChild(el("span", "service__price", item.price));
      row.appendChild(head);
      if (item.note) row.appendChild(el("p", "service__note", item.note));
      list.appendChild(row);
    });
  }

  function renderWorks() {
    var grid = document.getElementById("works-grid");
    if (!(site.works || []).length) {
      document.getElementById("works").hidden = true;
      return;
    }
    (site.works || []).forEach(function (work) {
      var fig = el("figure", "work");
      var img = el("img");
      img.src = work.img;
      img.alt = work.caption || "Фото работы";
      img.loading = "lazy";
      fig.appendChild(img);
      if (work.caption) fig.appendChild(el("figcaption", null, work.caption));
      fig.addEventListener("click", function () { openPhoto(work); });
      grid.appendChild(fig);
    });
  }

  // просмотр фото на весь экран
  var lightbox = document.getElementById("lightbox");

  function openPhoto(work) {
    document.getElementById("lightbox-img").src = work.img;
    document.getElementById("lightbox-img").alt = work.caption || "";
    document.getElementById("lightbox-caption").textContent = work.caption || "";
    lightbox.hidden = false;
  }

  function closePhoto() {
    lightbox.hidden = true;
  }

  lightbox.addEventListener("click", closePhoto);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closePhoto();
  });

  var MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
    "августа", "сентября", "октября", "ноября", "декабря"];

  function formatDate(iso) {
    var parts = String(iso || "").split("-");
    if (parts.length < 3) return "";
    return Number(parts[2]) + " " + MONTHS[Number(parts[1]) - 1] + " " + parts[0];
  }

  function stars(rating) {
    var n = Math.max(0, Math.min(5, Math.round(Number(rating) || 0)));
    return "★★★★★".slice(0, n) + "☆☆☆☆☆".slice(0, 5 - n);
  }

  function reviewCard(r) {
    var card = el("article", "review card");
    var head = el("div", "review__head");
    head.appendChild(el("span", "review__name", r.name || "Клиент"));
    head.appendChild(el("span", "review__stars", stars(r.rating)));
    card.appendChild(head);
    card.appendChild(el("p", "review__text", r.text));
    if (r.date) card.appendChild(el("div", "review__date", formatDate(r.date)));
    return card;
  }

  var REVIEWS_PAGE = 5;

  function renderSummary(list) {
    var box = document.getElementById("reviews-summary");
    if (!list.length) return;
    var sum = list.reduce(function (acc, r) { return acc + (Number(r.rating) || 0); }, 0);
    var avg = (sum / list.length).toFixed(1).replace(".", ",");
    box.appendChild(el("span", "summary__avg", avg));
    box.appendChild(el("span", "review__stars", stars(sum / list.length)));
    box.appendChild(el("span", "muted", plural(list.length, "отзыв", "отзыва", "отзывов")));
  }

  function plural(n, one, few, many) {
    var m10 = n % 10, m100 = n % 100;
    var word = many;
    if (m10 === 1 && m100 !== 11) word = one;
    else if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) word = few;
    return n + " " + word;
  }

  function renderReviews(list) {
    var box = document.getElementById("reviews-list");
    var more = document.getElementById("reviews-more");
    box.innerHTML = "";
    if (!list.length) {
      box.appendChild(el("p", "muted", "Отзывов пока нет, ваш может быть первым."));
      return;
    }
    renderSummary(list);

    var shown = 0;
    function showNext() {
      list.slice(shown, shown + REVIEWS_PAGE).forEach(function (r) { box.appendChild(reviewCard(r)); });
      shown += REVIEWS_PAGE;
      more.hidden = shown >= list.length;
    }
    more.addEventListener("click", showNext);
    showNext();
  }

  function renderReviewButton() {
    var link = document.getElementById("review-link");
    if (!site.reviewsBot) {
      link.hidden = true;
      return;
    }
    link.href = "https://t.me/" + site.reviewsBot + "?start=review";
  }

  function loadReviews() {
    fetch("reviews.json", { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("reviews.json: " + res.status);
        return res.json();
      })
      .then(function (data) { renderReviews(data.reviews || []); })
      .catch(function () {
        var box = document.getElementById("reviews-list");
        box.innerHTML = "";
        box.appendChild(el("p", "muted", "Не получилось загрузить отзывы, попробуйте обновить страницу."));
      });
  }

  function renderFooter() {
    var year = new Date().getFullYear();
    document.getElementById("footer-text").textContent = "© " + year + " " + site.name + ", " + site.city;
  }

  function renderContacts() {
    var box = document.getElementById("contacts-list");
    var phone = el("p", null, "Телефон: ");
    var link = el("a", null, site.phone);
    link.href = phoneHref(site.phone);
    phone.appendChild(link);
    box.appendChild(phone);
    if (site.telegram) {
      var tg = el("p", null, "Telegram: ");
      var tgLink = el("a", null, "@" + String(site.telegram).replace(/^@/, ""));
      tgLink.href = telegramHref();
      tg.appendChild(tgLink);
      box.appendChild(tg);
    }
    if (site.hours) box.appendChild(el("p", null, "Работаю: " + site.hours));
    if (site.area) box.appendChild(el("p", null, "Выезжаю: " + site.area));
  }

  applyColor();
  renderHero();
  renderBottomBar();
  renderAbout();
  renderServices();
  renderWorks();
  renderContacts();
  renderFooter();
  renderReviewButton();
  loadReviews();
})();
