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
      if (r.status === 401) {
        location.replace("welcome.html");
        return null;
      }
      return r.ok ? r.json() : null;
    })
    .then(function (user) {
      if (!user) return;
      var nav = document.querySelector(".nav");
      if (!nav) return;
      var out = document.createElement("a");
      out.href = "#";
      out.textContent = "خروج";
      out.addEventListener("click", function (e) {
        e.preventDefault();
        fetch("/api/auth/logout", { method: "POST" }).finally(function () {
          location.replace("welcome.html");
        });
      });
      nav.appendChild(out);
    })
    .catch(function () {});
})();

(function () {
  var KINDS = {
    "books.html": "book",
    "exams.html": "exam",
    "solutions.html": "solution",
    "summaries.html": "summary"
  };

  var page = location.pathname.split("/").pop();
  var kind = KINDS[page];
  if (!kind) return;

  var box = document.querySelector(".empty");
  if (!box) return;

  var canSave = !!(window.EliteOffline && window.caches);
  var savedIds = {};

  var emptyText = box.textContent.trim();
  var list = document.createElement("div");
  list.className = "file-list";
  box.parentNode.insertBefore(list, box);

  var all = [];
  var current = "الكل";

  function showMessage(text) {
    box.querySelector("p").textContent = text;
    box.hidden = false;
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

  function render() {
    var files = all.filter(function (f) {
      return current === "الكل" || f.subject === current;
    });
    list.innerHTML = "";

    if (!files.length) {
      showMessage(current === "الكل" ? emptyText : "لا توجد ملفات في هذه المادة بعد.");
      return;
    }

    box.hidden = true;
    files.forEach(function (f) {
      var href = "viewer.html?id=" + f.id;

      var card = document.createElement("div");
      card.className = "file-card";

      var info = document.createElement("a");
      info.className = "file-info";
      info.href = href;

      var title = document.createElement("span");
      title.className = "file-title";
      title.textContent = f.title;

      var meta = document.createElement("span");
      meta.className = "file-meta";
      meta.textContent = f.subject + (f.year ? " • " + f.year : "");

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

      card.appendChild(info);
      card.appendChild(actions);
      list.appendChild(card);
    });
  }

  document.querySelectorAll(".chip").forEach(function (chip) {
    chip.addEventListener("click", function () {
      document.querySelectorAll(".chip").forEach(function (c) {
        c.classList.remove("active");
      });
      chip.classList.add("active");
      current = chip.textContent.trim();
      render();
    });
  });

  showMessage("جاري التحميل...");
  fetch("/api/files?kind=" + kind)
    .then(function (r) {
      if (!r.ok) throw new Error("bad response");
      return r.json();
    })
    .then(function (data) {
      all = data;
      return loadSaved();
    })
    .then(render)
    .catch(function () {
      showMessage("تعذّر الاتصال بالخادم. تحقق من الإنترنت وحاول مرة أخرى.");
    });
})();