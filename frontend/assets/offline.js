(function () {
  var CACHE = "elite-pdfs";
  var KEY = "elite_saved";

  function readSaved() {
    try {
      return JSON.parse(localStorage.getItem(KEY)) || {};
    } catch (e) {
      return {};
    }
  }

  function writeSaved(data) {
    try {
      localStorage.setItem(KEY, JSON.stringify(data));
    } catch (e) {}
  }

  function pdfUrl(id) {
    return "/api/files/" + id + "/pdf";
  }

  function meta(id) {
    return readSaved()[id] || null;
  }

  function has(id) {
    if (!window.caches) return Promise.resolve(false);
    return caches.open(CACHE).then(function (cache) {
      return cache.match(pdfUrl(id)).then(function (hit) {
        return !!hit;
      });
    });
  }

  function list() {
    if (!window.caches) return Promise.resolve([]);
    var all = readSaved();
    var ids = Object.keys(all);
    return caches
      .open(CACHE)
      .then(function (cache) {
        return Promise.all(
          ids.map(function (id) {
            return cache.match(pdfUrl(id)).then(function (hit) {
              return hit ? all[id] : null;
            });
          })
        );
      })
      .then(function (items) {
        return items.filter(Boolean).sort(function (a, b) {
          return b.savedAt - a.savedAt;
        });
      });
  }

  function save(id) {
    if (!window.caches) return Promise.reject(new Error("unsupported"));
    return Promise.all([
      fetch("/api/files/" + id).then(function (r) {
        if (!r.ok) throw new Error("details");
        return r.json();
      }),
      fetch(pdfUrl(id)).then(function (r) {
        if (!r.ok) throw new Error("pdf");
        return r;
      })
    ]).then(function (results) {
      var info = results[0];
      return caches
        .open(CACHE)
        .then(function (cache) {
          return cache.put(pdfUrl(id), results[1]);
        })
        .then(function () {
          var all = readSaved();
          all[id] = {
            id: info.id,
            title: info.title,
            subject: info.subject,
            kind: info.kind,
            year: info.year,
            savedAt: Date.now()
          };
          writeSaved(all);
          if (navigator.storage && navigator.storage.persist) {
            navigator.storage.persist();
          }
        });
    });
  }

  function remove(id) {
    var all = readSaved();
    delete all[id];
    writeSaved(all);
    if (!window.caches) return Promise.resolve();
    return caches.open(CACHE).then(function (cache) {
      return cache.delete(pdfUrl(id));
    });
  }

  window.EliteOffline = {
    meta: meta,
    has: has,
    list: list,
    save: save,
    remove: remove
  };
})();