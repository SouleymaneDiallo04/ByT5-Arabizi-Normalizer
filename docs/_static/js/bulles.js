// Bulles des graphiques, au survol et au clavier. Sans ce script, les valeurs
// restent lisibles dans le tableau replié sous chaque figure.
(() => {
  const bulle = document.createElement("div");
  bulle.className = "bulle";
  bulle.hidden = true;
  document.body.appendChild(bulle);

  const montrer = (marque) => {
    bulle.textContent = marque.dataset.bulle;
    bulle.hidden = false;
    const cible = marque.querySelector(".point, .barre") || marque;
    const r = cible.getBoundingClientRect();
    const large = document.documentElement.clientWidth;
    const gauche = Math.min(
      Math.max(8, r.left + r.width / 2 - bulle.offsetWidth / 2),
      large - bulle.offsetWidth - 8);
    const dessus = r.top - bulle.offsetHeight - 10;
    bulle.style.left = `${gauche + window.scrollX}px`;
    bulle.style.top = `${(dessus > 8 ? dessus : r.bottom + 10) + window.scrollY}px`;
  };
  const cacher = () => { bulle.hidden = true; };

  document.querySelectorAll(".graphique .marque").forEach((marque) => {
    marque.addEventListener("pointerenter", () => montrer(marque));
    marque.addEventListener("pointerleave", cacher);
    marque.addEventListener("focus", () => montrer(marque));
    marque.addEventListener("blur", cacher);
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") cacher(); });
})();
