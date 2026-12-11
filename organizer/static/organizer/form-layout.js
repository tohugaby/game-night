// Grand écran : la veillée et la compagnie sont côte à côte, de même hauteur quand la fiche détaillée
// est repliée. Quand on déplie la fiche, la veillée doit garder cette hauteur (ni rétrécir, ni s'étirer).
// On mesure donc la hauteur « fiche repliée » en masquant un instant le contenu de la fiche (classe
// .measuring, sans refermer la fiche), puis on la fixe en min-height sur la veillée.
(function () {
  "use strict";
  const form = document.getElementById("party-form");
  const card = form && form.querySelector(".party-card");
  if (!card) return;
  const wide = window.matchMedia("(min-width: 1100px)");

  function sync() {
    card.style.minHeight = "";
    if (!wide.matches || !form.querySelector(".player:not(.hidden) details.prefs[open]")) return;
    form.classList.add("measuring");
    const collapsedHeight = card.getBoundingClientRect().height;
    form.classList.remove("measuring");
    card.style.minHeight = collapsedHeight + "px";
  }

  // « toggle » ne remonte pas dans la page : on l'écoute en phase de capture.
  form.addEventListener("toggle", sync, true);
  form.addEventListener("click", (e) => { if (e.target.closest(".tab, .tab-add, .remove-player, #demo-fill")) setTimeout(sync, 0); });
  form.addEventListener("form:changed", () => setTimeout(sync, 0));  // formulaire rempli ou remis à zéro
  window.addEventListener("resize", sync);
  sync();
})();
