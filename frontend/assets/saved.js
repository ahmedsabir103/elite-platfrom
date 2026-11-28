(function () {
  var list = document.getElementById("saved-list");
  var empty = document.getElementById("saved-empty");
  var KINDS = { book: "كتاب", exam: "امتحان", solution: "حل", summary: "مذكرة" };

  function render(items) {
    list.innerHTML = "";
    if (!items.length) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;

    items.forEach(function (f) {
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
      meta.textContent = [KINDS[f.kind], f.subject, f.year]
        .filter(Boolean)
        .join(" • ");

      info.appendChild(title);
      info.appendChild(meta);

      var actions = document.createElement("div");
      actions.className = "file-actions";

      var open = document.createElement("a");
      open.className = "file-open";
      open.href = href;
      open.textContent = "فتح الملف";

      var remove = document.createElement("button");
      remove.type = "button";
      remove.className = "file-save";
      remove.dataset.saved = "1";
      remove.textContent = "إزالة من المحفوظة";
      remove.addEventListener("click", function () {
        remove.disabled = true;
        EliteOffline.remove(f.id).then(load);
      });

      actions.appendChild(open);
      actions.appendChild(remove);
      card.appendChild(info);
      card.appendChild(actions);
      list.appendChild(card);
    });
  }

  function load() {
    if (!window.EliteOffline || !window.caches) {
      empty.querySelector("p").textContent =
        "الحفظ للعمل بدون إنترنت غير متاح في هذا المتصفح.";
      empty.hidden = false;
      return;
    }
    EliteOffline.list().then(render);
  }

  load();
})();