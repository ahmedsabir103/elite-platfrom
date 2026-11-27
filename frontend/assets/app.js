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
      var card = document.createElement("div");
      card.className = "file-card";

      var title = document.createElement("span");
      title.className = "file-title";
      title.textContent = f.title;

      var meta = document.createElement("span");
      meta.className = "file-meta";
      meta.textContent = f.subject + (f.year ? " • " + f.year : "");

      card.appendChild(title);
      card.appendChild(meta);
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
      render();
    })
    .catch(function () {
      showMessage("تعذّر الاتصال بالخادم. تحقق من الإنترنت وحاول مرة أخرى.");
    });
})();