(function () {
  var message = document.getElementById("login-message");
  var config = null;
  var libraryReady = false;

  function showMessage(text) {
    message.textContent = text;
    message.hidden = false;
  }

  function onCredential(response) {
    message.hidden = true;
    fetch("/api/auth/google", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ credential: response.credential })
    })
      .then(function (r) {
        if (r.ok) {
          location.replace("index.html");
          return;
        }
        return r.json().then(function (data) {
          showMessage(data.detail || "تعذّر تسجيل الدخول.");
        });
      })
      .catch(function () {
        showMessage("تعذّر الاتصال بالخادم. تحقق من الإنترنت وحاول مرة أخرى.");
      });
  }

  function tryInit() {
    if (!config || !libraryReady) return;
    google.accounts.id.initialize({
      client_id: config.google_client_id,
      callback: onCredential
    });
    google.accounts.id.renderButton(document.getElementById("google-button"), {
      theme: "outline",
      shape: "pill",
      width: Math.min(360, window.innerWidth - 44),
      size: "large",
      text: "signin_with",
      locale: "ar"
    });
  }

  window.onGoogleLibraryLoad = function () {
    libraryReady = true;
        message.hidden = true;
    tryInit();
  };

  setTimeout(function () {
    if (!libraryReady) {
      showMessage("تعذّر تحميل تسجيل الدخول من جوجل. تحقق من الإنترنت وأعد تحميل الصفحة.");
    }
  }, 10000);

  // من سجّل دخوله من قبل يذهب مباشرة إلى الصفحة الرئيسية
  fetch("/api/me")
    .then(function (r) {
      if (r.ok) location.replace("index.html");
    })
    .catch(function () {});

  fetch("/api/config")
    .then(function (r) { return r.json(); })
    .then(function (c) {
      config = c;
      tryInit();
    })
    .catch(function () {
      showMessage("تعذّر الاتصال بالخادم. تحقق من الإنترنت وحاول مرة أخرى.");
    });
})();