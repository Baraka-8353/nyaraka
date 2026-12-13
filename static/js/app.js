(function () {
  "use strict";

  // ---- Mapendekezo ya majina wakati wa kuandika kwenye kisanduku cha kutafuta
  var input = document.getElementById("q");
  var list = document.getElementById("suggest");
  if (input && list) {
    var timer = null, controller = null;
    var hide = function () { list.hidden = true; list.innerHTML = ""; };
    input.addEventListener("input", function () {
      clearTimeout(timer);
      var value = input.value.trim();
      if (value.length < 2) { hide(); return; }
      timer = setTimeout(function () {
        if (controller) controller.abort();
        controller = new AbortController();
        fetch(list.dataset.url + "?q=" + encodeURIComponent(value), {signal: controller.signal, credentials: "same-origin"})
          .then(function (r) { return r.json(); })
          .then(function (data) {
            list.innerHTML = "";
            data.suggestions.forEach(function (s) {
              var li = document.createElement("li");
              var a = document.createElement("a");
              a.href = list.dataset.detail.replace("0", s.id);
              a.textContent = s.title;           // textContent: salama dhidi ya XSS
              li.appendChild(a);
              list.appendChild(li);
            });
            list.hidden = data.suggestions.length === 0;
          })
          .catch(function () {});
      }, 200);
    });
    document.addEventListener("click", function (e) { if (!list.contains(e.target) && e.target !== input) hide(); });
    input.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  }

  // ---- Upload: buruta-na-achia na kuonyesha jina la faili
  var drop = document.getElementById("drop");
  var file = document.getElementById("id_file");
  var fname = document.getElementById("fname");
  if (drop && file) {
    var show = function () { fname.textContent = file.files.length ? file.files[0].name : ""; };
    drop.addEventListener("click", function () { file.click(); });
    drop.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
    ["dragenter", "dragover"].forEach(function (t) {
      drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.add("over"); });
    });
    ["dragleave", "drop"].forEach(function (t) {
      drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.remove("over"); });
    });
    drop.addEventListener("drop", function (e) {
      if (e.dataTransfer.files.length) { file.files = e.dataTransfer.files; show(); }
    });
    file.addEventListener("change", show);
    var form = drop.closest("form");
    form.addEventListener("submit", function () {
      var btn = form.querySelector("button[type=submit]");
      btn.disabled = true; btn.textContent = "Inachakata nyaraka… tafadhali subiri";
    });
  }
})();
