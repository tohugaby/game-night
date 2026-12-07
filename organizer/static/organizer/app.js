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
  addPlayer(); addPlayer();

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

  // ---------- Affichage du résultat (aucun innerHTML : les textes du LLM sont échappés) ----------
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => { if (v !== null && v !== undefined) node.setAttribute(k, v); });
    children.flat().forEach((c) => { if (c !== null && c !== undefined && c !== "") node.append(c instanceof Node ? c : String(c)); });
    return node;
  }
  function safeLink(url, text) {
    try {
      const u = new URL(url);
      if (u.protocol === "https:" || u.protocol === "http:") return el("a", { href: u.href, target: "_blank", rel: "noopener noreferrer" }, text);
    } catch (e) {}
    return null;
  }
  function renderGame(g) {
    const meta = [];
    if (g.duration_min) meta.push(g.duration_min + " min de jeu");
    if (g.rules_explanation_min) meta.push(g.rules_explanation_min + " min de règles");
    if (g.players_satisfied && g.players_satisfied.length) meta.push("contente : " + g.players_satisfied.join(", "));
    const links = [g.bgg_url && safeLink(g.bgg_url, "Fiche BGG"), g.buy_url && safeLink(g.buy_url, "Acheter")].filter(Boolean);
    const linkSpan = el("span", { class: "meta" });
    links.forEach((l, i) => { if (i) linkSpan.append(" · "); linkSpan.append(l); });
    return el("div", { class: "game" },
      el("strong", null, g.name || "(jeu sans nom)"),
      meta.length ? el("div", { class: "meta" }, meta.join(" · ")) : null,
      links.length ? linkSpan : null);
  }
  function renderProposal(p) {
    const card = el("article", { class: "card proposal" },
      el("h3", null, (p.rank ? "#" + p.rank + " " : "") + (p.title || "Proposition")),
      p.reason ? el("p", { class: "meta" }, p.reason) : null);
    (p.games || []).forEach((g) => card.append(renderGame(g)));
    if (p.schedule && p.schedule.length) {
      const table = el("table", { class: "schedule" });
      p.schedule.forEach((s) => table.append(el("tr", null,
        el("td", null, (s.start || "") + (s.end ? " – " + s.end : "")), el("td", null, s.label || s.game || ""))));
      card.append(el("h4", null, "Planning"), table);
    }
    return card;
  }
  const PROFILE_FIELDS = [
    ["themes", "Univers"], ["mode", "Mode"], ["type", "Type"], ["luck", "Hasard"], ["complexity", "Complexité"],
    ["max_game_duration_min", "Durée max (min)"], ["games_to_replay", "À rejouer"], ["games_to_try", "À essayer"],
    ["games_to_avoid", "À éviter"], ["personal_note", "Note"],
  ];
  function renderProfile(pr) {
    const items = PROFILE_FIELDS
      .map(([key, label]) => [label, Array.isArray(pr[key]) ? pr[key].join(", ") : pr[key]])
      .filter(([, v]) => v !== null && v !== undefined && v !== "");
    const ul = el("ul", null, items.map(([label, v]) => el("li", null, label + " : " + v)));
    return el("div", { class: "game" },
      el("strong", null, pr.nickname || "?"),
      pr.source_text ? el("div", { class: "meta" }, "« " + pr.source_text + " »") : null,
      items.length ? ul : el("div", { class: "meta" }, "Aucune préférence particulière."));
  }
  function renderResult(data, req) {
    const box = document.getElementById("result");
    box.replaceChildren();
    const proposals = (data && Array.isArray(data.proposals)) ? data.proposals : [];
    if (!proposals.length) {
      box.append(el("div", { class: "status error" }, (data && data.message) || "Aucune proposition reçue. Voir la réponse brute ci-dessous."));
    } else {
      box.append(el("h2", null, "Nos propositions"));
      proposals.slice().sort((a, b) => (a.rank || 99) - (b.rank || 99)).forEach((p) => box.append(renderProposal(p)));
    }
    if (data && Array.isArray(data.rejected_requests) && data.rejected_requests.length) {
      const ul = el("ul", { class: "rejected" });
      data.rejected_requests.forEach((r) => ul.append(el("li", null, (r.nickname ? r.nickname + " : " : "") + (r.message || ""))));
      box.append(el("section", { class: "card" }, el("h3", null, "Demandes écartées"), ul));
    }
    if (data && Array.isArray(data.player_profiles) && data.player_profiles.length) {
      const det = el("details", { class: "card" }, el("summary", null, "Ce que l'IA a compris de chaque joueur"));
      data.player_profiles.forEach((pr) => det.append(renderProfile(pr)));
      box.append(det);
    }
    // Pour vérifier ce qui est envoyé et reçu (utile en démo et au débogage).
    box.append(
      el("details", null, el("summary", null, "Requête envoyée (JSON)"), el("pre", null, JSON.stringify(req, null, 2))),
      el("details", null, el("summary", null, "Réponse brute du workflow (JSON)"), el("pre", null, JSON.stringify(data, null, 2))));
  }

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
    box.replaceChildren(el("div", { class: "status loading" }, "Analyse des envies et recherche des jeux… (cela peut prendre une minute)"));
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
