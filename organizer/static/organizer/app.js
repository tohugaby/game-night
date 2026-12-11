// Formulaire de la soirée (contrat JSON V1) : un onglet par joueur, préférences repliables,
// listes de jeux par autocomplétion. Aucun innerHTML : tous les textes sont insérés comme texte.
(function () {
  "use strict";
  const form = document.getElementById("party-form");
  const apiUrl = form.dataset.apiUrl;
  const gamesUrl = form.dataset.gamesUrl;
  const maxText = Number(form.dataset.maxText) || 1000;
  const csrfToken = form.querySelector("input[name=csrfmiddlewaretoken]").value;
  const vocab = JSON.parse(document.getElementById("vocabulary-data").textContent);
  const el = window.SoireeRender.el;
  const renderResult = window.SoireeRender.renderResult;
  const jdr = document.body.classList.contains("theme-jdr");
  document.getElementById("party-date").value = new Date().toISOString().slice(0, 10);

  const GAME_LISTS = [
    ["owned_games", "Jeux possédés", "Jeux qu'il peut apporter"],
    ["games_to_replay", "Jeux à rejouer", ""],
    ["games_to_try", "Jeux à essayer", "Jeux qu'il aimerait découvrir"],
    ["games_to_avoid", "Jeux à éviter", ""],
  ];
  const tabsEl = document.getElementById("player-tabs");
  const addBtn = document.getElementById("add-player");
  const panelsEl = document.getElementById("players");
  let counter = 0;

  // ---------- Petits constructeurs de champs ----------
  function field(labelText, control, hint) {
    const id = control.id || (control.id = "f" + Math.random().toString(36).slice(2, 9));
    return el("div", { class: "field" },
      el("label", { for: id }, labelText),
      control,
      hint ? el("p", { class: "hint" }, hint) : null);
  }
  function select(name, items, emptyLabel) {
    const s = el("select", { "data-key": name });
    s.append(el("option", { value: "" }, emptyLabel || "Indifférent"));
    (items || []).forEach((it) => s.append(el("option", { value: it.value }, it.label)));
    return s;
  }
  function checkboxes(name, items) {
    const box = el("div", { class: "checks", "data-key": name, role: "group" });
    (items || []).forEach((it) => {
      const id = "c" + Math.random().toString(36).slice(2, 9);
      box.append(el("label", { class: "check", for: id },
        el("input", { type: "checkbox", id: id, value: it.value }), " " + it.label));
    });
    return box;
  }

  // ---------- Autocomplétion des jeux ----------
  function gamePicker(key, labelText, hint) {
    const wrap = el("div", { class: "game-picker", "data-key": key });
    const chips = el("div", { class: "game-chips" });
    const input = el("input", { type: "text", placeholder: "Tapez au moins 2 lettres…", autocomplete: "off",
      role: "combobox", "aria-expanded": "false", "aria-autocomplete": "list" });
    const list = el("ul", { class: "suggestions hidden", role: "listbox" });
    wrap.selected = new Map();
    let timer = null, lastQuery = "", active = -1, results = [];

    function addGame(g) {
      if (wrap.selected.has(g.bgg_id)) return;
      wrap.selected.set(g.bgg_id, { bgg_id: g.bgg_id, name: g.name });
      const remove = el("button", { type: "button", class: "chip-remove", "aria-label": "Retirer " + g.name }, "×");
      const chip = el("span", { class: "game-chip" }, g.name + (g.year ? " (" + g.year + ")" : ""), remove);
      remove.addEventListener("click", () => { wrap.selected.delete(g.bgg_id); chip.remove(); });
      chips.append(chip);
    }
    wrap.addGame = addGame;
    function close() { list.classList.add("hidden"); input.setAttribute("aria-expanded", "false"); active = -1; }
    function show(items, message) {
      results = items; active = -1;
      list.replaceChildren();
      if (message) list.append(el("li", { class: "suggestion-empty" }, message));
      items.forEach((g, i) => {
        const li = el("li", { role: "option", class: "suggestion" }, g.name, g.year ? el("span", { class: "meta" }, " " + g.year) : null);
        li.addEventListener("mousedown", (e) => { e.preventDefault(); choose(i); });
        list.append(li);
      });
      list.classList.toggle("hidden", !items.length && !message);
      input.setAttribute("aria-expanded", String(!list.classList.contains("hidden")));
    }
    function choose(i) {
      if (!results[i]) return;
      addGame(results[i]); input.value = ""; lastQuery = ""; close();
    }
    function highlight() {
      [...list.querySelectorAll(".suggestion")].forEach((li, i) => li.classList.toggle("active", i === active));
    }
    input.addEventListener("input", () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) { close(); return; }
      timer = setTimeout(async () => {
        if (q === lastQuery) return;
        lastQuery = q;
        try {
          const resp = await fetch(gamesUrl + "?q=" + encodeURIComponent(q));
          const data = await resp.json();
          if (input.value.trim() !== q) return;
          show(data.results || [], data.error || ((data.results || []).length ? null : "Aucun jeu trouvé"));
        } catch (e) { show([], "Recherche indisponible"); }
      }, 250);
    });
    input.addEventListener("keydown", (e) => {
      if (list.classList.contains("hidden")) return;
      if (e.key === "ArrowDown") { e.preventDefault(); active = Math.min(active + 1, results.length - 1); highlight(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); active = Math.max(active - 1, 0); highlight(); }
      else if (e.key === "Enter") { e.preventDefault(); choose(active >= 0 ? active : 0); }
      else if (e.key === "Escape") { close(); }
    });
    input.addEventListener("blur", () => setTimeout(close, 150));
    wrap.append(chips, el("div", { class: "picker-box" }, input, list));
    input.setAttribute("aria-label", labelText);
    return el("div", { class: "field" }, el("label", null, labelText), wrap, hint ? el("p", { class: "hint" }, hint) : null);
  }

  // ---------- Joueurs : un onglet + un panneau chacun ----------
  function playerPanel(player, openPrefs) {
    counter += 1;
    const pid = "player-" + counter;
    const info = (player && player.player_info) || {};
    const nick = el("input", { type: "text", class: "nickname", maxlength: "40", placeholder: "Pseudo", required: "", "aria-label": "Pseudo (obligatoire)" });
    nick.value = (player && player.nickname) || "";
    const age = el("input", { type: "number", class: "age", min: "1", max: "120", placeholder: "Âge", required: "", "aria-label": "Âge (obligatoire)" });
    if (info.age) age.value = info.age;
    const text = el("textarea", { class: "player-text", maxlength: String(maxText),
      placeholder: "Ses envies, en texte libre (ex. : « Je veux bien refaire un Cthulhu, sinon un jeu de plateau pas linéaire »)" });
    text.value = (player && player.text) || "";
    const duration = el("input", { type: "number", "data-key": "max_game_duration_min", min: "5", max: "600", step: "5", placeholder: "Indifférent" });
    if (info.max_game_duration_min) duration.value = info.max_game_duration_min;

    const details = el("details", { class: "prefs" },
      el("summary", null, jdr ? "Fiche détaillée (facultatif)" : "Préférences détaillées (facultatif)"),
      el("div", { class: "row" },
        field("Expérience", select("experience", vocab.experience)),
        field("Mode préféré", select("preferred_mode", vocab.preferred_mode)),
        field("Complexité", select("complexity", vocab.complexity))),
      el("div", { class: "row" },
        field("Hasard", select("luck", vocab.luck)),
        field("Durée max par jeu (min)", duration)),
      el("div", { class: "field" }, el("label", null, "Types de jeux préférés"), checkboxes("preferred_types", vocab.types)),
      el("div", { class: "field" }, el("label", null, "Univers préférés"), checkboxes("preferred_themes", vocab.themes)),
      ...GAME_LISTS.map(([key, label, hint]) => gamePicker(key, label, hint)));

    const remove = el("button", { type: "button", class: "link remove-player" }, jdr ? "Congédier cet aventurier" : "Retirer ce joueur");
    const panel = el("div", { class: "player", id: pid, role: "tabpanel" },
      el("div", { class: "player-head" }, nick, age),
      field("Envies (texte libre)", text),
      details,
      el("div", { class: "player-actions" }, remove));

    // Préremplissage (bouton « Relancer » de l'archive)
    ["experience", "preferred_mode", "complexity", "luck"].forEach((k) => {
      const s = panel.querySelector('select[data-key="' + k + '"]');
      if (info[k]) s.value = info[k];
    });
    ["preferred_types", "preferred_themes"].forEach((k) => {
      (info[k] || []).forEach((v) => {
        const cb = panel.querySelector('[data-key="' + k + '"] input[value="' + CSS.escape(v) + '"]');
        if (cb) cb.checked = true;
      });
    });
    GAME_LISTS.forEach(([k]) => {
      const picker = panel.querySelector('.game-picker[data-key="' + k + '"]');
      (info[k] || []).forEach((g) => picker.addGame(g));
    });
    const hasPrefs = Object.keys(info).some((k) => k !== "age" && info[k] && (!Array.isArray(info[k]) || info[k].length));
    // Fiche détaillée repliée par défaut ; dépliée seulement pour montrer un scénario de démo.
    if (openPrefs && hasPrefs) details.open = true;

    const tab = el("button", { type: "button", class: "tab", role: "tab", "aria-controls": pid });
    const tabLabel = () => { tab.textContent = nick.value.trim() || "Joueur " + (indexOf(panel) + 1); };
    nick.addEventListener("input", tabLabel);
    tab.addEventListener("click", () => selectTab(panel));
    remove.addEventListener("click", () => {
      const wasActive = tab.classList.contains("active");
      tab.remove(); panel.remove(); refresh();
      if (wasActive) selectTab(panelsEl.querySelector(".player"));
    });
    panel.tab = tab; panel.tabLabel = tabLabel;
    tabsEl.insertBefore(tab, addBtn);
    panelsEl.append(panel);
    refresh();
    return panel;
  }
  function indexOf(panel) { return [...panelsEl.querySelectorAll(".player")].indexOf(panel); }
  function refresh() {
    const panels = [...panelsEl.querySelectorAll(".player")];
    panels.forEach((p) => { p.tabLabel(); p.querySelector(".remove-player").disabled = panels.length <= 1; });
  }
  function selectTab(panel) {
    if (!panel) return;
    panelsEl.querySelectorAll(".player").forEach((p) => {
      const on = p === panel;
      p.classList.toggle("hidden", !on);
      p.tab.classList.toggle("active", on);
      p.tab.setAttribute("aria-selected", String(on));
    });
  }
  addBtn.addEventListener("click", () => { const p = playerPanel(); selectTab(p); p.querySelector(".nickname").focus(); });

  // Remplit tout le formulaire à partir d'une demande (archive « Relancer » ou scénario de démo).
  function fillForm(data, openPrefs) {
    panelsEl.querySelectorAll(".player").forEach((p) => { p.tab.remove(); p.remove(); });
    data.players.forEach((p) => playerPanel(p, openPrefs));
    const party = data.party || {};
    if (party.date) document.getElementById("party-date").value = party.date;
    document.getElementById("party-start").value = party.start_time || "20:00";
    document.getElementById("party-end").value = party.end_time || "23:30";
    document.getElementById("organizer-note").value = party.organizer_note || "";
    selectTab(panelsEl.querySelector(".player"));
    form.dispatchEvent(new Event("form:changed"));  // form-layout.js recalcule les hauteurs
  }
  // Formulaire vierge (après un envoi accepté) : 2 joueurs vides, fiches repliées, date du jour.
  function resetForm() {
    fillForm({ players: [{}, {}], party: { date: new Date().toISOString().slice(0, 10) } });
    showFormErrors([]);
  }

  // Préremplissage depuis une demande archivée, sinon 2 joueurs vides.
  const prefillEl = document.getElementById("prefill-data");
  const prefill = prefillEl ? JSON.parse(prefillEl.textContent) : null;
  if (prefill && Array.isArray(prefill.players) && prefill.players.length) {
    fillForm(prefill);
  } else {
    playerPanel(); playerPanel();
    selectTab(panelsEl.querySelector(".player"));
  }

  // Scénarios de démo (réglage DEMO_SCENARIOS_ENABLED) : remplacent toute la saisie sauf la date.
  const scenariosEl = document.getElementById("demo-scenarios-data");
  if (scenariosEl) {
    const scenarios = JSON.parse(scenariosEl.textContent);
    document.getElementById("demo-fill").addEventListener("click", () => {
      const scenario = scenarios[Number(document.getElementById("demo-scenario").value)];
      if (!scenario) return;
      fillForm(scenario, true);
      showFormErrors([]);
      document.getElementById("result").replaceChildren();
    });
  }

  // ---------- Construction et validation de la requête (contrat V1) ----------
  // Le serveur Django refait toute la validation et ajoute party_id avant d'appeler n8n.
  function readPlayer(panel) {
    const val = (sel) => { const n = panel.querySelector(sel); return n && n.value.trim() ? n.value.trim() : null; };
    const checked = (k) => {
      const v = [...panel.querySelectorAll('[data-key="' + k + '"] input:checked')].map((c) => c.value);
      return v.length ? v : null;  // aucune case = indifférent
    };
    const info = {
      age: val(".age") ? Number(val(".age")) : null,
      experience: val('select[data-key="experience"]'),
      preferred_mode: val('select[data-key="preferred_mode"]'),
      preferred_types: checked("preferred_types"),
      preferred_themes: checked("preferred_themes"),
      complexity: val('select[data-key="complexity"]'),
      luck: val('select[data-key="luck"]'),
      max_game_duration_min: val('[data-key="max_game_duration_min"]') ? Number(val('[data-key="max_game_duration_min"]')) : null,
    };
    GAME_LISTS.forEach(([k]) => { info[k] = [...panel.querySelector('.game-picker[data-key="' + k + '"]').selected.values()]; });
    return { nickname: val(".nickname") || "", text: val(".player-text"), player_info_source: "formulaire", player_info: info };
  }
  function buildRequest() {
    return {
      party: {
        date: document.getElementById("party-date").value,
        start_time: document.getElementById("party-start").value || null,
        end_time: document.getElementById("party-end").value || null,
        organizer_note: document.getElementById("organizer-note").value.trim() || null,
      },
      players: [...panelsEl.querySelectorAll(".player")].map(readPlayer),
    };
  }
  function validate(req) {
    const errors = [];
    if (!req.party.date) errors.push("Indiquez la date de la soirée.");
    if (!req.party.start_time || !req.party.end_time) errors.push("Indiquez l'heure de début et l'heure de fin.");
    else if (req.party.start_time === req.party.end_time) errors.push("L'heure de fin doit être différente de l'heure de début.");
    if (req.players.length < 2) errors.push("Ajoutez au moins 2 joueurs.");
    req.players.forEach((p, i) => {
      const who = p.nickname || "Joueur " + (i + 1);
      if (!p.nickname) errors.push(who + " : le pseudo est obligatoire.");
      const age = p.player_info.age;
      if (!age || age < 1 || age > 120) errors.push(who + " : l'âge est obligatoire (entre 1 et 120).");
    });
    const nicks = req.players.map((p) => p.nickname.toLowerCase()).filter(Boolean);
    if (new Set(nicks).size !== nicks.length) errors.push("Deux joueurs ont le même pseudo.");
    return errors;
  }
  function focusFirstInvalid(req) {
    const idx = req.players.findIndex((p) => !p.nickname || !p.player_info.age);
    if (idx >= 0) selectTab(panelsEl.querySelectorAll(".player")[idx]);
  }

  // ---------- Appel au serveur Django (qui appelle n8n) ----------
  async function callApi(req) {
    let resp;
    try {
      resp = await fetch(apiUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify(req),
      });
    } catch (e) {
      throw { errors: ["Serveur injoignable. Vérifiez votre connexion."] };
    }
    let data;
    try { data = await resp.json(); } catch (e) { throw { errors: ["Réponse du serveur illisible (HTTP " + resp.status + ")."] }; }
    if (!resp.ok) throw data;
    return data;
  }

  // ---------- Soumission ----------
  const errBox = document.getElementById("form-error");
  function showFormErrors(errors) {
    errBox.classList.toggle("hidden", !errors.length);
    errBox.replaceChildren(...errors.map((e) => el("div", null, e)));
  }
  // Les erreurs affichées disparaissent dès que l'utilisateur corrige le formulaire.
  form.addEventListener("input", () => { if (!errBox.classList.contains("hidden")) showFormErrors(validate(buildRequest())); });
  // ---------- Attente et affichage du résultat ----------
  // n8n peut mettre plus d'une minute : le serveur répond tout de suite (statut « pending ») et on
  // interroge l'état de la demande toutes les 3 s. On peut quitter la page : un bandeau prévient
  // quand la soirée est prête, et le résultat s'affiche en revenant ici.
  const box = document.getElementById("result");
  const Pending = window.SoireePending;
  function showLoading(scroll) {
    // Plateau où roulent les dés 3D ; il reste masqué si l'animation ne peut pas s'afficher.
    const tray = el("div", { class: "dice-tray", "aria-hidden": "true" });
    box.replaceChildren(
      tray,
      el("div", { class: "status loading" }, jdr ? "Le maître du jeu consulte ses grimoires… (cela peut prendre une minute)" : "Analyse des envies et recherche des jeux… (cela peut prendre une minute)"),
      el("p", { class: "hint" }, "Vous pouvez continuer à naviguer sur le site : le résultat vous attendra ici."));
    Pending.dice(tray, "tray");
    // Nouvelle demande : on descend jusqu'au plateau pour voir les dés partir.
    if (scroll) box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }
  function showError(data) {
    const errs = (data && data.errors) || ["Erreur inattendue."];
    box.replaceChildren(el("div", { class: "status error", role: "alert" }, errs.join(" ")));
    if (data && data.request) box.append(el("details", null, el("summary", null, "Requête envoyée (JSON)"), el("pre", null, JSON.stringify(data.request, null, 2))));
  }
  function showFinal(data, quiet) {
    if (data.status === "success") renderResult(data.response, data.request);
    else if (data.status === "error") showError(data);
    else if (data.status === "cancelled") box.replaceChildren(el("div", { class: "status cancelled", role: "status" }, data.message || "Préparation annulée."));
    else box.replaceChildren();  // demande introuvable (session expirée) : rien à afficher
    if (quiet) { Pending.clear(data.archive_id); Pending.indicator(null); }
    else Pending.done(data);  // alerte « soirée prête » + nettoyage de l'en-tête
  }
  // Une seule demande suivie à la fois : un nouvel envoi remplace le suivi du précédent.
  let stopWatch = null;
  function follow(id) {
    if (stopWatch) stopWatch();
    showLoading();
    Pending.indicator("loading", id);
    stopWatch = Pending.watch(id, (data) => showFinal(data));
  }

  // Le bouton reste actif : une fois la demande acceptée, le formulaire est remis à zéro, ce qui évite
  // de relancer deux fois la même recherche. Seul l'envoi en cours (quelques dixièmes de seconde) est protégé.
  let sending = false;
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (sending) return;
    const req = buildRequest();
    const errors = validate(req);
    showFormErrors(errors);
    if (errors.length) { focusFirstInvalid(req); return; }

    sending = true;
    if (stopWatch) { stopWatch(); stopWatch = null; }
    showLoading(true);
    try {
      const data = await callApi(req);
      resetForm();  // demande acceptée par le serveur : on repart d'un formulaire vierge
      if (data.status === "pending") {
        Pending.set(data.archive_id);
        follow(data.archive_id);
      } else {
        showFinal(data, true);  // WORKFLOW_ASYNC=0 : la réponse est déjà là
      }
    } catch (e) {
      showError(e);  // saisie conservée pour pouvoir la corriger
    } finally {
      sending = false;
    }
  });

  // Retour sur la page : lien « Voir le résultat » du bandeau (?result=<id>) ou demande encore en cours.
  const resultParam = new URLSearchParams(window.location.search).get("result");
  const resumeId = /^\d+$/.test(resultParam || "") ? Number(resultParam) : (Pending.get() || {}).id;
  if (resumeId) {
    showLoading();
    Pending.fetchStatus(resumeId).then((data) => {
      // Le formulaire reste vierge (remis à zéro après l'envoi) : la saisie se relit dans « Requête envoyée ».
      // Résultat déjà arrivé (lien « Voir le résultat ») : on l'affiche sans nouvelle alerte.
      if (data.status === "pending") follow(resumeId); else showFinal(data, true);
    }).catch(() => follow(resumeId));
  }
})();
