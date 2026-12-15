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
  // Vignette BGG (colonne games.thumbnail) : seulement une adresse https, sinon rien.
  function safeImage(url, className) {
    try {
      const u = new URL(url);
      if (u.protocol !== "https:") return null;
      const img = el("img", { class: className, src: u.href, alt: "", loading: "lazy", referrerpolicy: "no-referrer", width: "80", height: "80" });
      img.addEventListener("error", () => img.remove());  // image introuvable : la carte reste sans médaillon
      return img;
    } catch (e) { return null; }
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
  // Seules les valeurs présentes dans la table vocabulary sont affichées (demande de Tom, 12 déc.) :
  // une valeur inconnue est ignorée.
  const known = (field, value) => Object.prototype.hasOwnProperty.call(GAME_LABELS[field] || {}, value);
  const knownValues = (field, raw) => (Array.isArray(raw) ? raw : (raw ? [raw] : [])).filter((v) => known(field, v));
  // Icône de chaque valeur de vocabulary (une valeur sans icône s'affiche sans).
  const ICONS = {
    mode: { competitive: "⚔️", cooperative: "🤝", mixed: "🎭" },
    types: { strategy: "♟️", thematic: "📜", family: "🏡", party: "🎉", abstract: "🔷", wargame: "🎖️", children: "🧸", customizable_card_game: "🃏" },
    themes: { fantasy: "🐉", adventure: "🧭", science_fiction: "🚀", horror: "💀", economy: "💰", war: "🛡️", historical: "🏛️",
              civilization: "🏺", nature: "🌿", mystery: "🔍", humor: "😂", party: "🥳" },
  };
  const icon = (field, value) => (ICONS[field] || {})[value] || "";
  const withIcon = (field, value) => (icon(field, value) ? icon(field, value) + " " : "") + GAME_LABELS[field][value];

  // Note de chaque joueur pour ce jeu (0 à 10, calculée en Python par le nœud 6a) : une pastille par joueur,
  // mise en avant pour les joueurs contents (liste players_satisfied, seuil fixé dans n8n). Rien si la réponse n'a pas de notes.
  const decimal = (value) => String(Math.round(value * 10) / 10).replace(".", ",");
  function renderScores(g) {
    const scores = (g.player_scores && typeof g.player_scores === "object")
      ? Object.entries(g.player_scores).filter(([, value]) => typeof value === "number") : [];
    if (!scores.length) return null;
    const happy = new Set(g.players_satisfied || []);
    const group = typeof g.group_score === "number" ? " · groupe " + decimal(g.group_score) : "";
    return el("div", { class: "scores" },
      el("div", { class: "scores-title" }, "Notes sur 10" + group),
      el("ul", { class: "score-list" }, scores.map(([nickname, value]) =>
        el("li", { class: "score" + (happy.has(nickname) ? " happy" : ""),
                   title: nickname + " : " + decimal(value) + "/10" + (happy.has(nickname) ? " (content)" : "") },
          el("span", { class: "score-name" }, nickname),
          el("b", { class: "score-value" }, decimal(value))))));
  }
  // Un jeu proposé = une carte à jouer :
  //   ruban et cadre à la couleur du mode ; illustration et police du titre selon l'univers principal
  //   (le 1er univers connu de la liste) ; emblèmes ronds pour les univers ; types en légende.
  function renderGame(g) {
    const mode = knownValues("mode", g.mode)[0];
    const themes = knownValues("themes", g.themes);
    const types = knownValues("types", g.types);
    const mainTheme = themes[0];
    const meta = [];
    if (g.duration_min) meta.push(g.duration_min + " min de jeu");
    if (g.rules_explanation_min) meta.push(g.rules_explanation_min + " min de règles");
    const scores = renderScores(g);
    // Anciennes réponses sans notes par joueur : on garde la liste des joueurs contents en texte.
    if (!scores && g.players_satisfied && g.players_satisfied.length) meta.push("contente : " + g.players_satisfied.join(", "));
    const links = [g.bgg_url && safeLink(g.bgg_url, "Fiche BGG"), g.buy_url && safeLink(g.buy_url, "Acheter")].filter(Boolean);
    const linkSpan = el("span", { class: "meta links" });
    links.forEach((l, i) => { if (i) linkSpan.append(" · "); linkSpan.append(l); });
    const emblems = themes.map((t) => el("span", { class: "emblem th-" + t, title: GAME_LABELS.themes[t], role: "img", "aria-label": GAME_LABELS.themes[t] }, icon("themes", t)));
    return el("div", { class: "game-card" + (mode ? " md-" + mode : ""), "data-mode": mode || null },
      mode ? el("div", { class: "ribbon" }, withIcon("mode", mode)) : null,
      el("div", { class: "art " + (mainTheme ? "th-" + mainTheme : "th-none") + (g.thumbnail ? " has-thumb" : "") },
        g.thumbnail ? safeImage(g.thumbnail, "thumb") : null,
        mainTheme ? el("span", { class: "art-icon", "aria-hidden": "true" }, icon("themes", mainTheme)) : null,
        el("strong", { class: "game-title" }, g.name || "(jeu sans nom)")),
      emblems.length ? el("div", { class: "emblems" }, emblems) : null,
      el("div", { class: "card-body" },
        themes.length ? el("div", { class: "theme-names" }, themes.map((t) => GAME_LABELS.themes[t]).join(" · ")) : null,
        types.length ? el("div", { class: "type-names" }, types.map((t) => withIcon("types", t)).join("  ·  ")) : null,
        // Phrase de présentation écrite par l'IA (nœud 6e-2) à partir de la description du jeu.
        g.pitch ? el("p", { class: "pitch" }, g.pitch) : null,
        scores,
        meta.length ? el("div", { class: "meta" }, meta.join(" · ")) : null,
        links.length ? linkSpan : null));
  }
  function renderProposal(p) {
    const card = el("article", { class: "card proposal", "data-rank": p.rank || "" },
      el("h3", null, p.title || "Proposition"),
      p.reason ? el("p", { class: "meta" }, p.reason) : null);
    const deck = el("div", { class: "deck" });
    (p.games || []).forEach((g) => deck.append(renderGame(g)));
    card.append(deck);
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
      box.append(el("div", { class: "status error" }, (data && data.message) || "Aucune proposition pour cette soirée : aucun jeu ne correspond à tous les critères. Assouplissez un critère (durée, complexité, hasard) puis relancez."));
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

  return { el: el, renderResult: renderResult };
})();
