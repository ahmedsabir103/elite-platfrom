(function () {
  var params = new URLSearchParams(location.search);
  var id = parseInt(params.get("id"), 10);
  var status = document.getElementById("viewer-status");
  var container = document.getElementById("viewer");
  var titleEl = document.getElementById("viewer-title");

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

  if (!window.pdfjsLib) {
    fail("تعذّر تحميل عارض الملفات. تحقق من الإنترنت وحاول مرة أخرى.");
    return;
  }

  pdfjsLib.GlobalWorkerOptions.workerSrc =
    "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";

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
    .getDocument("/api/files/" + id + "/pdf")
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