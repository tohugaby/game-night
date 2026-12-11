// Suivi d'une demande envoyée au workflow n8n, chargé sur toutes les pages.
// L'appel à n8n tourne en arrière-plan sur le serveur : on garde l'identifiant de la demande dans
// le navigateur (localStorage) et on demande son état toutes les 3 s jusqu'à la réponse.
// Hors de la page « Organiser », un bandeau indique que la soirée est en préparation, puis prête.
window.SoireePending = (function () {
  "use strict";
  const KEY = "soiree-pending";
  const INTERVAL_MS = 3000;
  const body = document.body;
  const statusBase = body.dataset.statusUrl;  // ex. /api/plan/ ; l'état est lu sur /api/plan/<id>/
  const indexUrl = body.dataset.indexUrl;

  function get() {
    try { return JSON.parse(localStorage.getItem(KEY)); } catch (e) { return null; }
  }
  function set(id) {
    try { localStorage.setItem(KEY, JSON.stringify({ id: id, since: Date.now() })); } catch (e) { /* navigation privée */ }
  }
  function clear(id) {
    const current = get();
    if (!id || (current && current.id === id)) { try { localStorage.removeItem(KEY); } catch (e) { /* rien */ } }
  }
  async function fetchStatus(id) {
    const resp = await fetch(statusBase + id + "/", { headers: { Accept: "application/json" } });
    if (resp.status === 404) return { status: "gone", archive_id: id };  // demande inconnue ou d'un autre navigateur
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    return resp.json();
  }
  // Interroge le serveur jusqu'à un état final, puis appelle onDone(data). Les coupures réseau sont réessayées.
  function watch(id, onDone) {
    let stopped = false;
    async function tick() {
      if (stopped) return;
      try {
        const data = await fetchStatus(id);
        if (data.status !== "pending") { onDone(data); return; }
      } catch (e) { /* on réessaie au prochain tour */ }
      setTimeout(tick, INTERVAL_MS);
    }
    tick();
    return function stop() { stopped = true; };
  }

  // ---------- Bandeau sur les autres pages ----------
  function banner(kind, text, link) {
    let box = document.getElementById("pending-banner");
    if (!box) {
      box = document.createElement("div");
      box.id = "pending-banner";
      box.setAttribute("role", "status");
      document.querySelector("main").prepend(box);
    }
    box.className = "pending-banner " + kind;
    box.replaceChildren(document.createTextNode(text));
    if (link) {
      const a = document.createElement("a");
      a.href = link.href; a.textContent = link.text;
      a.addEventListener("click", () => clear());
      box.append(" ", a);
    }
    if (kind !== "loading") {
      const close = document.createElement("button");
      close.type = "button"; close.className = "link"; close.textContent = "×";
      close.setAttribute("aria-label", "Fermer");
      close.addEventListener("click", () => { clear(); box.remove(); });
      box.append(close);
    }
  }
  const pending = get();
  if (pending && pending.id && body.dataset.page !== "index") {
    banner("loading", "Votre soirée est en préparation…");
    watch(pending.id, (data) => {
      const link = { href: indexUrl + "?result=" + data.archive_id, text: "Voir le résultat" };
      if (data.status === "success") banner("ready", "🎲 Votre soirée est prête !", link);
      else if (data.status === "error") banner("error", "La préparation de la soirée a échoué.", link);
      else { clear(); document.getElementById("pending-banner").remove(); }
    });
  }

  return { get: get, set: set, clear: clear, watch: watch, fetchStatus: fetchStatus };
})();
