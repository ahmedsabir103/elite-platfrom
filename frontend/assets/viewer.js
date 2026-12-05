(function () {
  var params = new URLSearchParams(location.search);
  var id = parseInt(params.get("id"), 10);
  var status = document.getElementById("viewer-status");
  var container = document.getElementById("viewer");
  var titleEl = document.getElementById("viewer-title");
  var saveBtn = document.getElementById("save-btn");
  var hint = document.getElementById("viewer-hint");

  document.getElementById("back").addEventListener("click", function (e) {
    if (history.length > 1) {
      e.preventDefault();
      history.back();
    }
  });

  function fail(message) {
    status.textContent = message;
    status.hidden = false;
  }

  if (!id) {
    fail("رابط الملف غير صحيح.");
    return;
  }

  // عنوان الملف: من المحفوظات أولًا (يعمل بدون إنترنت) ثم من الخادم
  var known = window.EliteOffline ? EliteOffline.meta(id) : null;
  if (known) {
    titleEl.textContent = known.title;
    document.title = known.title + " | مبادرة النخبة";
  }

  fetch("/api/files/" + id)
    .then(function (r) {
      if (!r.ok) throw new Error("not found");
      return r.json();
    })
    .then(function (f) {
      titleEl.textContent = f.title;
      document.title = f.title + " | مبادرة النخبة";
    })
    .catch(function () {});

  // زر الحفظ للعمل بدون إنترنت
  function setSaved(saved) {
    saveBtn.dataset.saved = saved ? "1" : "";
    saveBtn.textContent = saved ? "إزالة من المحفوظة" : "حفظ للعمل بدون إنترنت";
    hint.textContent = saved
      ? "هذا الملف محفوظ داخل متصفحك. تجده في صفحة «المحفوظة» وتفتحه بدون إنترنت."
      : "احفظ الملف ليبقى داخل متصفحك فتفتحه من صفحة «المحفوظة» بدون إنترنت.";
  }

  if (window.EliteOffline && window.caches) {
    EliteOffline.has(id).then(function (saved) {
      setSaved(saved);
      saveBtn.disabled = false;
    });

    saveBtn.addEventListener("click", function () {
      var saved = saveBtn.dataset.saved === "1";
      saveBtn.disabled = true;

      if (saved) {
        EliteOffline.remove(id)
          .then(function () {
            setSaved(false);
          })
          .finally(function () {
            saveBtn.disabled = false;
          });
        return;
      }

      saveBtn.textContent = "جاري الحفظ...";
      EliteOffline.save(id)
        .then(function () {
          setSaved(true);
        })
        .catch(function (err) {
          setSaved(false);
          hint.textContent =
            err && err.name === "QuotaExceededError"
              ? "لا توجد مساحة كافية في الجهاز لحفظ الملف."
              : "تعذّر الحفظ. تحقق من الإنترنت وحاول مرة أخرى.";
        })
        .finally(function () {
          saveBtn.disabled = false;
        });
    });
  } else {
    saveBtn.hidden = true;
    hint.textContent = "الحفظ للعمل بدون إنترنت غير متاح في هذا المتصفح.";
  }

  // عرض الملف
  if (!window.pdfjsLib) {
    fail("تعذّر تحميل عارض الملفات. أعد تحميل الصفحة وحاول مرة أخرى.");
    return;
  }

  pdfjsLib.GlobalWorkerOptions.workerSrc = "/assets/vendor/pdf.worker.min.js";

  function renderPage(pdf, n) {
    return pdf.getPage(n).then(function (page) {
      var width = Math.min(container.clientWidth - 24, 900);
      var base = page.getViewport({ scale: 1 });
      var scale = width / base.width;
      var ratio = window.devicePixelRatio || 1;
      var viewport = page.getViewport({ scale: scale * ratio });

      var canvas = document.createElement("canvas");
      canvas.className = "viewer-page";
      canvas.width = viewport.width;
      canvas.height = viewport.height;
      canvas.style.width = width + "px";
      canvas.style.height = viewport.height / ratio + "px";
      container.appendChild(canvas);

      return page.render({
        canvasContext: canvas.getContext("2d"),
        viewport: viewport
      }).promise;
    });
  }

  pdfjsLib
    .getDocument({
      url: "/api/files/" + id + "/pdf",
                  disableRange: false,
      disableStream: false,
      rangeChunkSize: 1048576})
    .promise.then(function (pdf) {
      status.hidden = true;
      var chain = Promise.resolve();
      for (var n = 1; n <= pdf.numPages; n++) {
        (function (pageNumber) {
          chain = chain.then(function () {
            return renderPage(pdf, pageNumber);
          });
        })(n);
      }
      return chain;
    })
    .catch(function () {
      fail("تعذّر فتح الملف. تحقق من الإنترنت أو حاول لاحقًا.");
    });
})();