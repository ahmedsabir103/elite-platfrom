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
      size: "large",
      shape: "rectangular",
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
      var registering = false;
  function field(id) { return document.getElementById(id); }

  field("f-toggle").addEventListener("click", function () {
    registering = !registering;
    message.hidden = true;
    field("f-name").hidden = !registering;
    field("f-submit").textContent = registering ? "إنشاء الحساب" : "دخول";
    this.textContent = registering ? "لديك حساب؟ سجّل دخولك" : "ليس لديك حساب؟ أنشئ حسابًا";
  });

  field("email-form").addEventListener("submit", function (e) {
    e.preventDefault();
    message.hidden = true;
    fetch(registering ? "/api/auth/register" : "/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: field("f-name").value,
        email: field("f-email").value,
        password: field("f-password").value
      })
    })
      .then(function (r) {
        if (r.ok) { location.replace("index.html"); return; }
        return r.json().then(function (data) {
          showMessage(typeof data.detail === "string" ? data.detail : "تحقق من البيانات.");
        });
      })
      .catch(function () { showMessage("تعذّر الاتصال بالخادم."); });
  });
  field("f-eye").addEventListener("click", function () {
    var p = field("f-password");
    p.type = p.type === "password" ? "text" : "password";
    this.textContent = p.type === "password" ? "إظهار" : "إخفاء";
  });

  field("f-toggle").addEventListener("click", function () {
    field("auth-title").textContent = registering ? "إنشاء حساب" : "تسجيل الدخول";
    field("f-password").autocomplete = registering ? "new-password" : "current-password";
    field("f-name").required = registering;
  });
})();