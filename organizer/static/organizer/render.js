// Affichage d'un résultat du workflow (page d'accueil et détail d'une archive).
// Aucun innerHTML : les textes venant du LLM sont toujours insérés comme texte.
window.SoireeRender = (function () {
  "use strict";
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
  // Libellés français des caractéristiques (table vocabulary, envoyés par la page dans « game-labels-data »).
  function readLabels() {
    const node = document.getElementById("game-labels-data");
    try { return node ? JSON.parse(node.textContent) || {} : {}; } catch (e) { return {}; }
  }
  const GAME_LABELS = readLabels();
  // Une valeur inconnue de la table est affichée telle quelle, sans tiret bas (« science_fiction » → « science fiction »).
  const labelOf = (field, value) => ((GAME_LABELS[field] || {})[value]) || String(value).replace(/_/g, " ");
  // Pastilles sous le titre du jeu : mode (coopératif, compétitif, mixte), types, puis univers.
  const TRAIT_FIELDS = [["mode", "Mode"], ["types", "Type"], ["themes", "Univers"]];
  function renderTraits(g) {
    const pills = [];
    TRAIT_FIELDS.forEach(([field, title]) => {
      const raw = g[field];
      const values = Array.isArray(raw) ? raw : (raw ? [raw] : []);
      values.filter((v) => v !== null && v !== undefined && v !== "").forEach((v) => pills.push(
        el("li", { class: "trait trait-" + field, "data-value": v, title: title }, labelOf(field, v))));
    });
    return pills.length ? el("ul", { class: "traits", "aria-label": "Caractéristiques du jeu" }, pills) : null;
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
      renderTraits(g),
      // Phrase de présentation écrite par l'IA (nœud 6e-2) à partir de la description du jeu.
      g.pitch ? el("p", { class: "pitch" }, g.pitch) : null,
      meta.length ? el("div", { class: "meta" }, meta.join(" · ")) : null,
      links.length ? linkSpan : null);
  }
  function renderProposal(p) {
    const card = el("article", { class: "card proposal", "data-rank": p.rank || "" },
      el("h3", null, p.title || "Proposition"),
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
  // Profils compris par le LLM : clés de la synthèse (themes, mode…) ou du contrat V1 (preferred_*).
  const PROFILE_FIELDS = [
    ["age", "Âge"], ["experience", "Expérience"], ["preferred_mode", "Mode"], ["mode", "Mode"],
    ["preferred_types", "Types"], ["type", "Type"], ["preferred_themes", "Univers"], ["themes", "Univers"],
    ["complexity", "Complexité"], ["luck", "Hasard"], ["max_game_duration_min", "Durée max (min)"],
    ["games_to_replay", "À rejouer"], ["games_to_try", "À essayer"], ["games_to_avoid", "À éviter"],
    ["personal_note", "Note"],
  ];
  const showValue = (v) => (v && typeof v === "object" ? v.name || JSON.stringify(v) : v);
  function renderProfile(pr) {
    const items = PROFILE_FIELDS
      .map(([key, label]) => [label, Array.isArray(pr[key]) ? pr[key].map(showValue).join(", ") : showValue(pr[key])])
      .filter(([, v]) => v !== null && v !== undefined && v !== "");
    const ul = el("ul", null, items.map(([label, v]) => el("li", null, label + " : " + v)));
    return el("div", { class: "game" },
      el("strong", null, pr.nickname || "?"),
      pr.source_text ? el("div", { class: "meta" }, "« " + pr.source_text + " »") : null,
      items.length ? ul : el("div", { class: "meta" }, "Aucune préférence particulière."));
  }
  function renderResult(data, req, box) {
    box = box || document.getElementById("result");
    box.replaceChildren();
    const proposals = (data && Array.isArray(data.proposals)) ? data.proposals : [];
    if (!proposals.length) {
      box.append(el("div", { class: "status error" }, (data && data.message) || "Aucune proposition reçue. Voir la réponse brute ci-dessous."));
    } else {
      box.append(el("h2", null, document.body.classList.contains("theme-jdr") ? "Les quêtes proposées" : "Nos propositions"));
      proposals.slice().sort((a, b) => (a.rank || 99) - (b.rank || 99)).forEach((p) => box.append(renderProposal(p)));
    }
    if (data && Array.isArray(data.rejected_requests) && data.rejected_requests.length) {
      const ul = el("ul", { class: "rejected" });
      data.rejected_requests.forEach((r) => ul.append(el("li", null, (r.nickname ? r.nickname + " : " : "") + (r.message || ""))));
      box.append(el("section", { class: "card" }, el("h3", null, "Demandes écartées"), ul));
    }
    if (data && Array.isArray(data.player_profiles) && data.player_profiles.length) {
      const det = el("details", { class: "card" }, el("summary", null, document.body.classList.contains("theme-jdr") ? "Fiches de personnage (ce que l'IA a compris)" : "Ce que l'IA a compris de chaque joueur"));
      data.player_profiles.forEach((pr) => det.append(renderProfile(pr)));
      box.append(det);
    }
    // Pour vérifier ce qui est envoyé et reçu (utile en démo et au débogage).
    box.append(
      el("details", null, el("summary", null, "Requête envoyée (JSON)"), el("pre", null, JSON.stringify(req, null, 2))),
      el("details", null, el("summary", null, "Réponse brute du workflow (JSON)"), el("pre", null, JSON.stringify(data, null, 2))));
  }

  return { el: el, renderResult: renderResult, renderTraits: renderTraits };
})();
