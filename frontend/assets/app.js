if ("serviceWorker" in navigator) {
  window.addEventListener("load", function () {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
  });
}

// الحارس ورابط المحفوظة
(function () {
  var page = location.pathname.split("/").pop();
  if (page === "welcome.html") return;

  var navBar = document.querySelector(".nav");
  if (navBar) {
    var savedLink = document.createElement("a");
    savedLink.href = "saved.html";
    savedLink.textContent = "المحفوظة";
    if (page === "saved.html") savedLink.className = "active";
    navBar.appendChild(savedLink);
  }

  fetch("/api/me")
    .then(function (r) {
      if (r.status === 401) location.replace("welcome.html");
    })
    .catch(function () {});
})();

// البحث والتصفية وقوائم الملفات
(function () {
  var KINDS = {
    "books.html": "book",
    "exams.html": "exam",
    "solutions.html": "solution",
    "summaries.html": "summary"
  };
  var KIND_ONE = { book: "كتاب", exam: "امتحان", solution: "حل", summary: "مذكرة" };
  var PAGE_SIZE = 30;

  var page = location.pathname.split("/").pop();
  var isHome = page === "" || page === "index.html";
  var isSearch = page === "search.html";
  var fixedKind = KINDS[page] || null;

  // البحث من الصفحة الرئيسية ينقل إلى صفحة النتائج
  if (isHome) {
    var homeInput = document.querySelector(".search");
    if (homeInput) {
      homeInput.addEventListener("keydown", function (e) {
        var value = homeInput.value.trim();
        if (e.key === "Enter" && value) {
          location.href = "search.html?q=" + encodeURIComponent(value);
        }
      });
    }
    return;
  }

  if (!fixedKind && !isSearch) return;

  var box = document.querySelector(".empty");
  var chipsBox = document.getElementById("subject-chips") || document.querySelector(".chips");
  if (!box || !chipsBox) return;

  var canSave = !!(window.EliteOffline && window.caches);
  var savedIds = {};
  var emptyText = box.textContent.trim();

  var kind = fixedKind || "";
  var subject = "";
  var year = "";
  var q = isSearch ? (new URLSearchParams(location.search).get("q") || "").trim() : "";
  var offset = 0;
  var total = 0;
  var ticket = 0;
  var timer = null;

  // أدوات البحث: خانة بحث وقائمة سنوات
  var tools = document.createElement("div");
  tools.className = "list-tools";
  var input = document.createElement("input");
  input.type = "search";
  input.className = "search";
  input.placeholder = isSearch ? "مثال: رياضيات امتحان 2022" : "ابحث في هذه الصفحة...";
  input.value = q;
  var yearSelect = document.createElement("select");
  yearSelect.className = "year-select";
  yearSelect.hidden = true;
  tools.appendChild(input);
  tools.appendChild(yearSelect);
  chipsBox.parentNode.insertBefore(tools, chipsBox);

  var countEl = document.createElement("p");
  countEl.className = "result-count";
  countEl.hidden = true;
  var list = document.createElement("div");
  list.className = "file-list";
  var moreBtn = document.createElement("button");
  moreBtn.type = "button";
  moreBtn.className = "more-btn";
  moreBtn.hidden = true;
  box.parentNode.insertBefore(countEl, box);
  box.parentNode.insertBefore(list, box);
  box.parentNode.insertBefore(moreBtn, box);

  function showMessage(text) {
    box.querySelector("p").textContent = text;
    box.hidden = false;
  }

  function hasFilters() {
    return !!(q || subject || year);
  }

  function setSaveState(btn, saved) {
    btn.dataset.saved = saved ? "1" : "";
    btn.textContent = saved ? "إزالة من المحفوظة" : "حفظ للعمل بدون إنترنت";
  }

  function toggleSave(id, btn) {
    var wasSaved = btn.dataset.saved === "1";
    btn.disabled = true;
    var action;
    if (wasSaved) {
      btn.textContent = "جاري الإزالة...";
      action = EliteOffline.remove(id).then(function () {
        delete savedIds[id];
        setSaveState(btn, false);
      });
    } else {
      btn.textContent = "جاري الحفظ...";
      action = EliteOffline.save(id).then(function () {
        savedIds[id] = true;
        setSaveState(btn, true);
      });
    }
    action
      .catch(function () {
        btn.textContent = "تعذّر الحفظ، حاول مرة أخرى";
        setTimeout(function () {
          setSaveState(btn, wasSaved);
        }, 2500);
      })
      .finally(function () {
        btn.disabled = false;
      });
  }

  function loadSaved() {
    if (!canSave) return Promise.resolve();
    return EliteOffline.list()
      .then(function (items) {
        savedIds = {};
        items.forEach(function (item) {
          savedIds[item.id] = true;
        });
      })
      .catch(function () {});
  }

  function addCards(items) {
    items.forEach(function (f) {
      var href = "viewer.html?id=" + f.id;

      var cardEl = document.createElement("div");
      cardEl.className = "file-card";

      var info = document.createElement("a");
      info.className = "file-info";
      info.href = href;

      var title = document.createElement("span");
      title.className = "file-title";
      title.textContent = f.title;

      var meta = document.createElement("span");
      meta.className = "file-meta";
      var parts = [];
      if (isSearch) parts.push(KIND_ONE[f.kind]);
      parts.push(f.subject);
      if (f.year) parts.push(f.year);
      meta.textContent = parts.join(" • ");

      info.appendChild(title);
      info.appendChild(meta);

      var actions = document.createElement("div");
      actions.className = "file-actions";

      var open = document.createElement("a");
      open.className = "file-open";
      open.href = href;
      open.textContent = "فتح الملف";
      actions.appendChild(open);

      if (canSave) {
        var saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.className = "file-save";
        setSaveState(saveBtn, !!savedIds[f.id]);
        saveBtn.addEventListener("click", function () {
          toggleSave(f.id, saveBtn);
        });
        actions.appendChild(saveBtn);
      }

      cardEl.appendChild(info);
      cardEl.appendChild(actions);
      list.appendChild(cardEl);
    });
  }

  function load(reset) {
    if (reset) {
      offset = 0;
      total = 0;
      list.innerHTML = "";
    }
    countEl.hidden = true;
    moreBtn.hidden = true;

    if (isSearch && !hasFilters() && !kind) {
      showMessage("اكتب ما تبحث عنه، مثل: رياضيات امتحان 2022");
      return;
    }

    var myTicket = ++ticket;
    if (reset) showMessage("جاري التحميل...");

    var p = new URLSearchParams();
    if (q) p.set("q", q);
    if (kind) p.set("kind", kind);
    if (subject) p.set("subject", subject);
    if (year) p.set("year", year);
    p.set("limit", PAGE_SIZE);
    p.set("offset", offset);

    fetch("/api/files?" + p.toString())
      .then(function (r) {
        if (!r.ok) throw new Error("bad response");
        return r.json();
      })
      .then(function (data) {
        if (myTicket !== ticket) return;
        total = data.total;
        addCards(data.items);
        offset += data.items.length;

        if (!total) {
          showMessage(
            hasFilters()
              ? "لا توجد نتائج مطابقة. جرّب كلمات أقل أو غيّر المادة أو السنة."
              : emptyText || "لا توجد ملفات بعد."
          );
          return;
        }
        box.hidden = true;
        countEl.textContent = "عدد النتائج: " + total;
        countEl.hidden = false;
        moreBtn.hidden = offset >= total;
        moreBtn.textContent = "عرض المزيد (" + (total - offset) + ")";
        moreBtn.disabled = false;
      })
      .catch(function () {
        if (myTicket !== ticket) return;
        showMessage("تعذّر الاتصال بالخادم. إن كنت بدون إنترنت فافتح ما حفظته من صفحة «المحفوظة».");
      });
  }

  function makeChip(label, value) {
    var chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip" + (subject === value ? " active" : "");
    chip.textContent = label;
    chip.addEventListener("click", function () {
      subject = value;
      Array.prototype.forEach.call(chipsBox.children, function (c) {
        c.classList.remove("active");
      });
      chip.classList.add("active");
      load(true);
    });
    return chip;
  }

  // أزرار المواد وقائمة السنوات تُبنى من البيانات نفسها
  function loadFacets() {
    fetch("/api/facets" + (kind ? "?kind=" + kind : ""))
      .then(function (r) {
        if (!r.ok) throw new Error("bad response");
        return r.json();
      })
      .then(function (data) {
        chipsBox.innerHTML = "";
        chipsBox.appendChild(makeChip("الكل", ""));
        data.subjects.forEach(function (s) {
          chipsBox.appendChild(makeChip(s.name, s.name));
        });

        yearSelect.innerHTML = "";
        var any = document.createElement("option");
        any.value = "";
        any.textContent = "كل السنوات";
        yearSelect.appendChild(any);
        data.years.forEach(function (y) {
          var option = document.createElement("option");
          option.value = y;
          option.textContent = y;
          if (String(y) === String(year)) option.selected = true;
          yearSelect.appendChild(option);
        });
        yearSelect.hidden = !data.years.length || kind === "book";
      })
      .catch(function () {});
  }

  // تبويبات النوع في صفحة البحث فقط
  if (isSearch) {
    var tabs = document.createElement("div");
    tabs.className = "chips kind-chips";
    [["", "الكل"], ["book", "الكتب"], ["exam", "الامتحانات"], ["solution", "الحلول"], ["summary", "المذكرات"]].forEach(function (pair) {
      var tab = document.createElement("button");
      tab.type = "button";
      tab.className = "chip" + (kind === pair[0] ? " active" : "");
      tab.textContent = pair[1];
      tab.addEventListener("click", function () {
        kind = pair[0];
        subject = "";
        year = "";
        Array.prototype.forEach.call(tabs.children, function (c) {
          c.classList.remove("active");
        });
        tab.classList.add("active");
        loadFacets();
        load(true);
      });
      tabs.appendChild(tab);
    });
    chipsBox.parentNode.insertBefore(tabs, chipsBox);
  }

  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      q = input.value.trim();
      if (isSearch) {
        history.replaceState(null, "", q ? "?q=" + encodeURIComponent(q) : location.pathname);
      }
      load(true);
    }, 300);
  });

  yearSelect.addEventListener("change", function () {
    year = yearSelect.value;
    load(true);
  });

  moreBtn.addEventListener("click", function () {
    moreBtn.disabled = true;
    load(false);
  });

  loadSaved().then(function () {
    loadFacets();
    load(true);
  });
})();