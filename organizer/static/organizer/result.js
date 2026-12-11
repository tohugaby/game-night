// Page d'une soirée lancée (/soiree/<id>/) : dés 3D et messages pendant la préparation,
// puis propositions, profils compris par l'IA et JSON envoyé / reçu (render.js).
// L'état est lu toutes les 3 s (pending.js) ; on peut quitter la page, la pastille d'en-tête prend le relais.
(function () {
  "use strict";
  const box = document.getElementById("result");
  const id = Number(box.dataset.archiveId);
  const Pending = window.SoireePending;
  const el = window.SoireeRender.el;
  const jdr = document.body.classList.contains("theme-jdr");
  const hint = document.getElementById("leave-hint");
  const cancelBtn = document.getElementById("cancel-party");

  function showLoading() {
    // Plateau où roulent les dés 3D ; il disparaît si l'animation ne peut pas s'afficher.
    const tray = el("div", { class: "dice-tray", "aria-hidden": "true" });
    box.replaceChildren(tray, el("div", { class: "status loading" },
      jdr ? "Le maître du jeu consulte ses grimoires… (cela peut prendre une minute)" : "Analyse des envies et recherche des jeux… (cela peut prendre une minute)"));
    hint.classList.remove("hidden");
    cancelBtn.classList.remove("hidden");
    Pending.dice(tray, "tray");
    Pending.indicator("loading", id);
  }
  function showRequest(data) {
    if (data && data.request) box.append(el("details", null, el("summary", null, "Requête envoyée (JSON)"), el("pre", null, JSON.stringify(data.request, null, 2))));
  }
  // alert : true quand le résultat arrive pendant qu'on regarde la page (alerte « soirée prête »).
  function showFinal(data, alert) {
    hint.classList.add("hidden");
    cancelBtn.classList.add("hidden");
    if (data.status === "success") {
      window.SoireeRender.renderResult(data.response, data.request, box);
    } else if (data.status === "error") {
      box.replaceChildren(el("div", { class: "status error", role: "alert" }, ((data.errors) || ["Erreur inattendue."]).join(" ")));
      showRequest(data);
    } else if (data.status === "cancelled") {
      box.replaceChildren(el("div", { class: "status cancelled", role: "status" }, data.message || "Préparation annulée."));
      showRequest(data);
    } else {
      box.replaceChildren(el("div", { class: "status error" }, "Soirée introuvable (lancée depuis un autre navigateur ?)."));
    }
    if (alert) Pending.done(data);
    else { Pending.clear(id); if ((Pending.get() || {}).id === undefined) Pending.indicator(null); }
  }
  function follow() {
    showLoading();
    Pending.watch(id, (data) => showFinal(data, true));
  }

  cancelBtn.addEventListener("click", async () => {
    if (!window.confirm("Annuler la préparation de cette soirée ?")) return;
    cancelBtn.disabled = true;
    await Pending.cancel(id);  // le suivi s'arrête et affiche « annulée »
    cancelBtn.disabled = false;
  });

  Pending.fetchStatus(id).then((data) => {
    if (data.status === "pending") { Pending.set(id); follow(); } else showFinal(data, false);
  }).catch(follow);
})();
