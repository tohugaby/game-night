(function () {
  "use strict";
  const form = document.getElementById("party-form");
  const apiUrl = form.dataset.apiUrl;
  const maxText = Number(form.dataset.maxText) || 1000;
  const csrfToken = form.querySelector("input[name=csrfmiddlewaretoken]").value;
  const durationSelect = document.getElementById("party-duration");
  document.getElementById("party-date").value = new Date().toISOString().slice(0, 10);

  // ---------- Joueurs ----------
  const playersEl = document.getElementById("players");
  function addPlayer(nickname, text) {
    const div = document.createElement("div");
    div.className = "player";
    const head = document.createElement("div");
    head.className = "player-head";
    const nick = document.createElement("input");
    nick.type = "text"; nick.className = "nickname"; nick.placeholder = "Pseudo"; nick.maxLength = 40;
    nick.value = nickname || "";
    nick.setAttribute("aria-label", "Pseudo du joueur");
    const remove = document.createElement("button");
    remove.type = "button"; remove.className = "link"; remove.textContent = "Retirer";
    remove.addEventListener("click", () => { div.remove(); refreshRemoveButtons(); });
    head.append(nick, remove);
    const ta = document.createElement("textarea");
    ta.className = "player-text"; ta.maxLength = maxText;
    ta.placeholder = "Ses envies, en texte libre (ex. : « Je veux bien refaire un Cthulhu, sinon un jeu de plateau pas linéaire »)";
    ta.value = text || "";
    ta.setAttribute("aria-label", "Envies du joueur");
    div.append(head, ta);
    playersEl.appendChild(div);
    refreshRemoveButtons();
    applyMode();
  }
  function refreshRemoveButtons() {
    const items = playersEl.querySelectorAll(".player");
    items.forEach((p) => { p.querySelector("button.link").disabled = items.length <= 1; });
  }
  document.getElementById("add-player").addEventListener("click", () => addPlayer());
  // Préremplissage depuis une demande archivée (bouton « Relancer »), sinon 2 joueurs vides.
  const prefillEl = document.getElementById("prefill-data");
  const prefill = prefillEl ? JSON.parse(prefillEl.textContent) : null;
  if (prefill && Array.isArray(prefill.players) && prefill.players.length) {
    prefill.players.forEach((p) => addPlayer(p.nickname, p.text));
    if (prefill.party) {
      if (prefill.party.date) document.getElementById("party-date").value = prefill.party.date;
      if (prefill.party.start_time) document.getElementById("party-start").value = prefill.party.start_time;
      if (prefill.party.total_duration_min) durationSelect.value = String(prefill.party.total_duration_min);
    }
    if (prefill.organizer_text) document.getElementById("organizer-text").value = prefill.organizer_text;
  } else {
    addPlayer(); addPlayer();
  }

  // ---------- Mode de saisie (A / B / A+B) ----------
  function currentMode() { return document.querySelector('input[name="input_mode"]:checked').value; }
  function applyMode() {
    const mode = currentMode();
    document.getElementById("organizer-block").classList.toggle("hidden", mode === "A");
    // En mode B, seuls les pseudos sont demandés.
    playersEl.querySelectorAll(".player-text").forEach((ta) => ta.classList.toggle("hidden", mode === "B"));
    document.getElementById("players-hint").textContent = mode === "B"
      ? "En mode « un texte pour tous », indiquez seulement les pseudos ici."
      : "Écrivez librement : univers, durée, jeux à rejouer ou à essayer… « J'aime tout » convient aussi.";
  }
  document.querySelectorAll('input[name="input_mode"]').forEach((r) => r.addEventListener("change", applyMode));

  // ---------- Construction et validation de la requête ----------
  // Le serveur Django refait la validation et ajoute party_id avant d'appeler n8n.
  function buildRequest() {
    const mode = currentMode();
    const date = document.getElementById("party-date").value;
    const players = [...playersEl.querySelectorAll(".player")].map((p) => ({
      nickname: p.querySelector(".nickname").value.trim(),
      text: mode === "B" ? null : p.querySelector(".player-text").value.trim(),
    })).filter((p) => p.nickname || p.text);
    const organizerText = mode === "A" ? null : document.getElementById("organizer-text").value.trim();
    return {
      party: {
        date: date,
        start_time: document.getElementById("party-start").value || null,
        total_duration_min: Number(durationSelect.value),
      },
      input_mode: mode,
      players: players,
      organizer_text: organizerText || null,
    };
  }
  function validate(req) {
    const errors = [];
    if (!req.party.date) errors.push("Indiquez la date de la soirée.");
    if (req.players.length < 2) errors.push("Ajoutez au moins 2 joueurs.");
    if (req.players.some((p) => !p.nickname)) errors.push("Chaque joueur doit avoir un pseudo.");
    const nicks = req.players.map((p) => p.nickname.toLowerCase());
    if (new Set(nicks).size !== nicks.length) errors.push("Deux joueurs ont le même pseudo.");
    if (req.input_mode === "A" && req.players.some((p) => !p.text)) errors.push("Chaque joueur doit écrire au moins quelques mots (même « j'aime tout »).");
    if (req.input_mode !== "A" && !req.organizer_text) errors.push("Écrivez le message de l'organisateur.");
    return errors;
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

  const el = window.SoireeRender.el;
  const renderResult = window.SoireeRender.renderResult;

  // ---------- Soumission ----------
  const errBox = document.getElementById("form-error");
  const submitBtn = document.getElementById("submit-btn");
  function showFormErrors(errors) {
    errBox.classList.toggle("hidden", !errors.length);
    errBox.replaceChildren(...errors.map((e) => el("div", null, e)));
  }
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const req = buildRequest();
    const errors = validate(req);
    showFormErrors(errors);
    if (errors.length) return;

    const box = document.getElementById("result");
    box.replaceChildren(el("div", { class: "status loading" }, document.body.classList.contains("theme-jdr") ? "Le maître du jeu consulte ses grimoires… (cela peut prendre une minute)" : "Analyse des envies et recherche des jeux… (cela peut prendre une minute)"));
    submitBtn.disabled = true;
    try {
      const data = await callApi(req);
      renderResult(data.response, data.request);
    } catch (e) {
      const errs = (e && e.errors) || ["Erreur inattendue."];
      box.replaceChildren(el("div", { class: "status error", role: "alert" }, errs.join(" ")));
      if (e && e.request) box.append(el("details", null, el("summary", null, "Requête envoyée (JSON)"), el("pre", null, JSON.stringify(e.request, null, 2))));
    } finally {
      submitBtn.disabled = false;
    }
  });
})();
