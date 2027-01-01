(function () {
  var b = document.body, raiz = b.dataset.raiz || "";
  var guarda = { le: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, poe: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
  var limpa = function (t) { return t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); };

  // tema
  var bt = document.querySelector(".tema");
  function pinta() { bt.textContent = b.classList.contains("light") ? "Tema escuro" : "Tema claro"; }
  if (guarda.le("mc-tema") === "light") b.classList.add("light");
  if (bt) { pinta(); bt.onclick = function () { b.classList.toggle("light"); guarda.poe("mc-tema", b.classList.contains("light") ? "light" : "dark"); pinta(); }; }

  // edição atrasada: diz com clareza, em vez de mostrar "hoje" de outro dia
  var hoje = new Date(Date.now() - 3 * 36e5).toISOString().slice(0, 10), v = document.getElementById("velha");
  if (v && b.dataset.edicao && b.dataset.edicao < hoje) v.hidden = false;

  // cidade escolhida da última vez
  if (b.dataset.cidade) guarda.poe("mc-cidade", b.dataset.cidade + "|" + b.dataset.url);
  var m = document.getElementById("minha"), salva = (guarda.le("mc-cidade") || "").split("|");
  if (m && salva[1] && /^[a-z]{2}\/[a-z-]+\/$/.test(salva[1])) {
    m.textContent = "Da última vez: ";
    var l = document.createElement("a"); l.href = raiz + salva[1]; l.textContent = salva[0]; m.appendChild(l);
  }

  // busca de cidade
  var c = document.getElementById("busca"), ul = document.getElementById("achadas"), lista = window.CIDADES || [], sel = -1;
  function mostra() {
    var q = limpa(c.value.trim()); ul.innerHTML = ""; sel = -1;
    if (!q) { ul.hidden = true; return; }
    var r = lista.filter(function (x) { return limpa(x.n).indexOf(q) >= 0 || limpa(x.e).indexOf(q) === 0 || x.u.toLowerCase() === q; }).slice(0, 8);
    r.forEach(function (x) {
      var li = document.createElement("li"), a = document.createElement("a"), s = document.createElement("span");
      a.href = raiz + x.l; a.textContent = x.n; s.className = "mut"; s.textContent = x.e; a.appendChild(s); li.appendChild(a); ul.appendChild(li);
    });
    if (!r.length) { var li = document.createElement("li"); li.style.padding = "10px 12px"; li.textContent = "Essa cidade ainda não está no piloto. São 53 por enquanto: as capitais e uma cidade turística por estado."; ul.appendChild(li); }
    ul.hidden = false;
  }
  if (c) {
    c.oninput = mostra;
    c.onkeydown = function (e) {
      var as = ul.querySelectorAll("a");
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { if (!as.length) return; e.preventDefault(); sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + as.length) % as.length; as.forEach(function (a, i) { a.classList.toggle("sel", i === sel); }); }
      if (e.key === "Enter" && as.length) { e.preventDefault(); location.href = as[Math.max(sel, 0)].href; }
      if (e.key === "Escape") ul.hidden = true;
    };
    document.addEventListener("click", function (e) { if (!e.target.closest(".busca")) ul.hidden = true; });
  }

  // mapa: tocar no estado mostra as cidades dele
  var f = document.getElementById("ficha");
  function abre(a) {
    document.querySelectorAll(".mapa a.on").forEach(function (x) { x.classList.remove("on"); });
    a.classList.add("on"); f.innerHTML = "";
    var t = document.createElement("b"); t.textContent = a.dataset.nome; f.appendChild(t);
    lista.filter(function (x) { return x.u === a.dataset.uf; }).forEach(function (x) {
      var l = document.createElement("a"), s = document.createElement("span"); l.href = raiz + x.l; l.textContent = x.n; s.textContent = x.t; l.appendChild(s); f.appendChild(l);
    });
  }
  if (f) document.querySelectorAll(".mapa a[data-uf]").forEach(function (a) {
    a.addEventListener("mouseenter", function () { abre(a); });
    a.addEventListener("focus", function () { abre(a); });
    a.addEventListener("click", function (e) { e.preventDefault(); abre(a); });
  });

  // filtro por assunto
  document.querySelectorAll(".filtro button").forEach(function (x) {
    x.onclick = function () {
      document.querySelectorAll(".filtro button").forEach(function (y) { y.setAttribute("aria-pressed", y === x); });
      document.querySelectorAll(".not>li").forEach(function (li) { li.hidden = !!x.dataset.t && li.dataset.t !== x.dataset.t; });
    };
  });
})();
