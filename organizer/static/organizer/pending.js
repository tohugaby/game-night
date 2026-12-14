// Suivi d'une demande envoyée au workflow n8n, chargé sur toutes les pages.
// L'appel à n8n tourne en arrière-plan sur le serveur : on garde l'identifiant de la demande dans
// le navigateur (localStorage) et on demande son état toutes les 3 s jusqu'à la réponse.
// - En-tête : une pastille « Soirée en préparation » puis « Soirée prête ! », cliquable vers le résultat.
// - À l'arrivée du résultat : une alerte (toast) en bas de l'écran et le titre de l'onglet qui change.
// - Pendant l'attente : des dés en 3D (dice.bundle.js, chargé seulement à ce moment-là).
// - Un bouton × à côté de la pastille annule la demande (l'archive a aussi son bouton « Annuler »).
// - Notification du navigateur si l'onglet est en arrière-plan (autorisation demandée une fois, au lancement).
window.SoireePending = (function () {
  "use strict";
  const KEY = "soiree-pending";
  const INTERVAL_MS = 3000;
  const body = document.body;
  const statusBase = body.dataset.statusUrl;  // ex. /api/plan/ ; l'état est lu sur /api/plan/<id>/
  const indexUrl = body.dataset.indexUrl;
  const resultBase = body.dataset.resultUrl;  // ex. /soiree/0/ ; la page d'une soirée est /soiree/<id>/
  const baseTitle = document.title;

  // ---------- Mémoire du navigateur ----------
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

  // ---------- Interrogation du serveur ----------
  async function fetchStatus(id) {
    const resp = await fetch(statusBase + id + "/", { headers: { Accept: "application/json" }, cache: "no-store" });
    if (resp.status === 404) return { status: "gone", archive_id: id };  // demande inconnue ou d'un autre navigateur
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    return resp.json();
  }
  // Interroge le serveur jusqu'à un état final, puis appelle onDone(data). Les coupures réseau sont réessayées.
  let watcher = null;  // suivi en cours : { id, finish(data) }, pour que l'annulation l'arrête tout de suite
  function watch(id, onDone) {
    let stopped = false;
    const finish = (data) => { if (stopped) return; stopped = true; if (watcher && watcher.id === id) watcher = null; onDone(data); };
    watcher = { id: id, finish: finish };
    async function tick() {
      if (stopped) return;
      try {
        const data = await fetchStatus(id);
        if (data.status !== "pending") { finish(data); return; }
      } catch (e) { /* on réessaie au prochain tour */ }
      setTimeout(tick, INTERVAL_MS);
    }
    tick();
    return function stop() { stopped = true; };
  }

  // ---------- Annulation ----------
  // Le serveur passe la demande en « annulée » ; n8n peut finir son travail, sa réponse ne la remplacera pas.
  async function cancel(id) {
    let data;
    try {
      const resp = await fetch(statusBase + id + "/cancel/", {
        method: "POST", headers: { Accept: "application/json", "X-CSRFToken": body.dataset.csrf || "" },
      });
      if (resp.status === 404) data = { status: "gone", archive_id: id };
      else data = await resp.json();  // 409 : déjà terminée, on reçoit son état final
    } catch (e) {
      return false;  // serveur injoignable : on laisse la pastille, l'utilisateur peut réessayer
    }
    if (watcher && watcher.id === id) watcher.finish(data);
    else done(data);
    return true;
  }

  // ---------- Dés 3D ----------
  // Le fichier des dés (~170 ko compressé) n'est téléchargé qu'au premier lancement d'une demande.
  // S'il ne charge pas (pas de WebGL, réseau), on garde l'affichage simple : rien ne casse.
  function dice(el, mode) {
    // Plateau : retiré si la 3D est impossible ; pastille : on garde le sablier.
    const fail = () => { if (mode === "tray") el.remove(); };
    if (!el) return;
    if (!body.dataset.diceUrl) { fail(); return; }
    if (window.SoireeDice) { if (!window.SoireeDice.mount(el, mode)) fail(); return; }
    (window.SoireeDiceQueue = window.SoireeDiceQueue || []).push([el, mode]);
    if (!document.getElementById("dice-script")) {
      const s = document.createElement("script");
      s.id = "dice-script"; s.src = body.dataset.diceUrl; s.async = true;
      s.onerror = () => (window.SoireeDiceQueue || []).splice(0).forEach(([e, m]) => { if (m === "tray") e.remove(); });
      document.head.append(s);
    }
  }

  // Dé devant le titre de la page : il passe en 3D une fois la page chargée (le fichier est ensuite en cache).
  const titleDice = document.querySelector(".title-dice");
  if (titleDice) {
    const go = () => dice(titleDice, "logo");
    if ("requestIdleCallback" in window) requestIdleCallback(go, { timeout: 2500 }); else setTimeout(go, 800);
  }

  function resultUrl(id) { return resultBase ? resultBase.replace(/0\/$/, id + "/") : indexUrl; }
  // Vrai sur la page de cette soirée (/soiree/<id>/) : le résultat s'y affiche sur place (result.js).
  function shownHere(id) {
    const box = body.dataset.page === "result" && document.getElementById("result");
    return !!box && Number(box.dataset.archiveId) === Number(id);
  }

  // ---------- Pastille dans l'en-tête ----------
  const notif = document.getElementById("notif");
  const cancelBtn = document.getElementById("notif-cancel");
  function indicator(state, id) {
    if (!notif) return;
    const labels = {
      loading: "⏳ Soirée en préparation…",
      success: "🎲 Soirée prête !",
      error: "⚠ Demande en échec",
    };
    if (cancelBtn) { cancelBtn.classList.toggle("hidden", state !== "loading"); cancelBtn.dataset.id = id || ""; }
    // replaceChildren : retire aussi le mini d20, ce qui arrête son animation.
    if (!labels[state]) { notif.replaceChildren(); notif.classList.add("hidden"); return; }
    notif.className = "notif " + state;
    if (state === "loading") {
      // Un petit d20 en 3D remplace le sablier dès qu'il est prêt.
      const icon = document.createElement("span");
      icon.className = "notif-dice"; icon.setAttribute("aria-hidden", "true"); icon.textContent = "⏳";
      notif.replaceChildren(icon, document.createTextNode(" " + labels[state].slice(2)));
      dice(icon, "mini");
    } else {
      notif.textContent = labels[state];
    }
    // Sur la page de la soirée, le résultat s'affiche sur place ; ailleurs, on y emmène.
    notif.href = shownHere(id) ? "#result" : resultUrl(id);
    notif.title = state === "loading" ? "Le workflow travaille, vous pouvez continuer à naviguer" : "Voir le résultat";
  }
  if (notif) notif.addEventListener("click", () => { if (!notif.classList.contains("loading")) clear(); });
  if (cancelBtn) cancelBtn.addEventListener("click", async () => {
    const id = Number(cancelBtn.dataset.id);
    if (!id || !window.confirm("Annuler la préparation de cette soirée ?")) return;
    cancelBtn.disabled = true;
    await cancel(id);
    cancelBtn.disabled = false;
  });
  // Boutons « Annuler » de l'archive (formulaires classiques) : confirmation avant l'envoi.
  document.addEventListener("submit", (ev) => {
    const msg = ev.target.dataset && ev.target.dataset.confirm;
    if (msg && !window.confirm(msg)) ev.preventDefault();
  });

  // ---------- Alerte (toast) à l'arrivée du résultat ----------
  function toast(data, linkHref) {
    const old = document.getElementById("toast");
    if (old) old.remove();
    const ok = data.status === "success";
    const box = document.createElement("div");
    box.id = "toast";
    box.className = "toast " + (ok ? "success" : "error");
    box.setAttribute("role", "alert");
    const text = document.createElement("span");
    text.textContent = ok ? "🎲 Votre soirée est prête !" : "⚠ La préparation de la soirée a échoué.";
    const link = document.createElement("a");
    link.href = linkHref; link.textContent = ok ? "Voir le résultat" : "Voir le détail";
    link.addEventListener("click", () => { clear(); box.remove(); });
    const close = document.createElement("button");
    close.type = "button"; close.className = "toast-close"; close.textContent = "×";
    close.setAttribute("aria-label", "Fermer");
    close.addEventListener("click", () => box.remove());
    box.append(text, link, close);
    body.append(box);
    // Onglet en arrière-plan : le titre signale l'arrivée du résultat jusqu'au retour sur l'onglet.
    if (document.hidden) {
      document.title = (ok ? "🎲 Soirée prête – " : "⚠ Échec – ") + baseTitle;
      document.addEventListener("visibilitychange", function back() {
        if (!document.hidden) { document.title = baseTitle; document.removeEventListener("visibilitychange", back); }
      });
    }
  }

  // ---------- Notification du navigateur ----------
  // Visible même depuis un autre onglet ou une autre application. L'autorisation est demandée une seule fois,
  // au clic sur « Préparer la soirée ». Elle n'existe qu'en HTTPS ou sur localhost (« contexte sécurisé ») :
  // ailleurs, ou si elle est refusée, on garde sans rien dire la pastille, l'alerte et le titre de l'onglet.
  const ASKED_KEY = "soiree-notify-asked";
  function notifySupported() { return window.isSecureContext && "Notification" in window; }
  // Renvoie une promesse qui se résout toujours (au plus tard après maxWaitMs) : l'envoi n'attend pas la réponse indéfiniment.
  function askNotify(maxWaitMs) {
    if (!notifySupported() || Notification.permission !== "default") return Promise.resolve();
    try { if (localStorage.getItem(ASKED_KEY)) return Promise.resolve(); localStorage.setItem(ASKED_KEY, "1"); } catch (e) { /* rien */ }
    let asked;
    try { asked = Promise.resolve(Notification.requestPermission()).catch(() => {}); } catch (e) { return Promise.resolve(); }
    return Promise.race([asked, new Promise((resolve) => setTimeout(resolve, maxWaitMs || 15000))]);
  }
  function notify(data, linkHref) {
    if (!document.hidden || !notifySupported() || Notification.permission !== "granted") return;
    const ok = data.status === "success";
    try {
      const n = new Notification(ok ? "🎲 Votre soirée est prête !" : "⚠ La préparation de la soirée a échoué", {
        body: ok ? "Cliquez pour voir les jeux proposés et le planning." : "Cliquez pour voir le détail de l'erreur.",
        icon: body.dataset.notifyIcon || undefined,
        tag: "soiree-" + data.archive_id,  // plusieurs onglets ouverts : une seule notification
      });
      n.onclick = () => {
        window.focus();
        n.close();
        if (linkHref !== "#result") { clear(data.archive_id); window.location.assign(linkHref); }
      };
    } catch (e) { /* ex. Chrome Android : notification impossible hors service worker, on n'insiste pas */ }
  }

  // Appelé quand la demande est terminée (ou annulée). Sur la page de la soirée, le résultat vient d'être affiché.
  function done(data) {
    if (data.status !== "success" && data.status !== "error") { clear(data.archive_id); indicator(null); return; }
    if (shownHere(data.archive_id)) {
      clear(data.archive_id);
      indicator(null);
      toast(data, "#result");
      notify(data, "#result");
    } else {
      indicator(data.status, data.archive_id);
      toast(data, resultUrl(data.archive_id));
      notify(data, resultUrl(data.archive_id));
    }
  }

  // Autres pages : on reprend le suivi de la demande en cours (sa propre page le fait elle-même).
  const pending = get();
  if (pending && pending.id && !shownHere(pending.id)) {
    indicator("loading", pending.id);
    watch(pending.id, done);
  }

  return { resultUrl: resultUrl, dice: dice, get: get, set: set, clear: clear, watch: watch, cancel: cancel, askNotify: askNotify, fetchStatus: fetchStatus, indicator: indicator, done: done };
})();
