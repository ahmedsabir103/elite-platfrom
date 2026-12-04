// يجعل الموقع يفتح بدون إنترنت. غيّر VERSION إذا أضفنا صفحات جديدة.
var VERSION = "v2";
var STATIC_CACHE = "elite-static-" + VERSION;
var PDF_CACHE = "elite-pdfs";

var PRECACHE = [
  "/search.html",
  "/manifest.json",
  "/assets/icon-180.png",
  "/assets/icon-192.png",
  "/assets/icon-512.png",
  "/assets/welcome.css",
  "/",
  "/index.html",
  "/welcome.html",
  "/books.html",
  "/exams.html",
  "/solutions.html",
  "/summaries.html",
  "/admins.html",
  "/about.html",
  "/contact.html",
  "/viewer.html",
  "/saved.html",
  "/assets/style.css",
  "/assets/app.js",
  "/assets/offline.js",
  "/assets/welcome.js",
  "/assets/viewer.js",
  "/assets/saved.js",
  "/assets/elite-logo.jpg",
  "/assets/vendor/pdf.min.js",
  "/assets/vendor/pdf.worker.min.js"
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches
      .open(STATIC_CACHE)
      .then(function (cache) {
        return Promise.all(
          PRECACHE.map(function (url) {
            return cache.add(url).catch(function () {});
          })
        );
      })
      .then(function () {
        return self.skipWaiting();
      })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches
      .keys()
      .then(function (keys) {
        return Promise.all(
          keys
            .filter(function (key) {
              return key.indexOf("elite-static-") === 0 && key !== STATIC_CACHE;
            })
            .map(function (key) {
              return caches.delete(key);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

// الصفحات والتنسيق: من الإنترنت أولًا، وإن تأخر أكثر من 3 ثوانٍ أو انقطع نستخدم النسخة المخزّنة
function networkFirst(request, timeoutMs) {
  return new Promise(function (resolve) {
    var done = false;

    function finish(response) {
      if (!done) {
        done = true;
        resolve(response);
      }
    }

    var timer = setTimeout(function () {
      caches.match(request, { ignoreSearch: true }).then(function (cached) {
        if (cached) finish(cached);
      });
    }, timeoutMs);

    fetch(request)
      .then(function (response) {
        clearTimeout(timer);
        if (response && response.ok) {
          var copy = response.clone();
          var key =
            request.mode === "navigate" ? new URL(request.url).pathname : request;
          caches.open(STATIC_CACHE).then(function (cache) {
            cache.put(key, copy);
          });
        }
        finish(response);
      })
      .catch(function () {
        clearTimeout(timer);
        caches.match(request, { ignoreSearch: true }).then(function (cached) {
          finish(cached || Response.error());
        });
      });
  });
}

// ملفات PDF المحفوظة: من المخزن أولًا
function pdfFirst(request, url) {
  return caches.open(PDF_CACHE).then(function (cache) {
    return cache.match(url.pathname).then(function (cached) {
      return cached || fetch(request);
    });
  });
}

// خطوط جوجل: تُخزَّن بعد أول تحميل
function fontStrategy(request) {
  return caches.open(STATIC_CACHE).then(function (cache) {
    return cache.match(request, { ignoreVary: true }).then(function (cached) {
      if (cached) return cached;
      return fetch(request.url, { mode: "cors" }).then(function (response) {
        if (response.ok) cache.put(request, response.clone());
        return response;
      });
    });
  });
}

self.addEventListener("fetch", function (event) {
  var request = event.request;
  if (request.method !== "GET") return;
  if (request.headers.has("range")) return;

  var url = new URL(request.url);

  if (url.origin !== self.location.origin) {
    if (
      url.hostname === "fonts.googleapis.com" ||
      url.hostname === "fonts.gstatic.com"
    ) {
      event.respondWith(fontStrategy(request));
    }
    return;
  }

  if (/^\/api\/files\/\d+\/pdf$/.test(url.pathname)) {
    event.respondWith(pdfFirst(request, url));
    return;
  }

  if (url.pathname.indexOf("/api/") === 0) return;
  if (url.pathname === "/sw.js") return;

  event.respondWith(networkFirst(request, 3000));
});