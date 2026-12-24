/* Tableau de bord : lit stats.json (écrit chaque nuit par le robot des statistiques). */
(function () {
"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const nf = n => Number(n || 0).toLocaleString("fr-FR");
const pct = x => (x * 100).toLocaleString("fr-FR", { maximumFractionDigits: x < 0.1 ? 1 : 0 }) + " %";
const RUB = { accueil: "Accueil", test: "Les 100 produits", secteurs: "Analyse détaillée", filieres: "Analyse : filières", armees: "Analyse : armées", carte: "Carte des dépendances", puissances: "Trois stratégies", comparaison: "Comparaison des puissances", partenaires: "Partenaires matière par matière", croisement: "Tableau croisé pays × matières", mannes: "Gisements de demain", afrique: "L'Afrique", producteurs: "Décisions des producteurs", ecarts: "Écarts entre sources", europe: "Europe", allies: "Nos voisins", actus: "Actualités", propositions: "Propositions", communs: "Communs numériques", couts: "Coût de l'indépendance", methode: "Méthode", souverainete: "Souveraineté", evaluation: "Méthode des partenaires", solidite: "Solidité des preuves", donnees: "Données", sources: "Sources", signer: "Avec qui signer", reussites: "Nos réussites", dependons: "Pays dont nous dépendons" };
let S = null, NOMS = {}, P = 30;

const get = u => fetch(u, { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null);

function jours(n) {
  const all = Object.keys(S.jours).sort();
  return all.slice(-n).map(d => [d, S.jours[d]]);
}
function somme(L, k) { return L.reduce((s, [, j]) => s + (j[k] || 0), 0); }
function fusion(L, k) { const o = {}; L.forEach(([, j]) => Object.entries(j[k] || {}).forEach(([a, b]) => { o[a] = (o[a] || 0) + b; })); return Object.entries(o).sort((a, b) => b[1] - a[1]); }
function label(v) {
  if (NOMS[v]) return "Fiche : " + NOMS[v];
  if (RUB[v]) return RUB[v];
  if (/^pays-[A-Z]{2}$/.test(v)) return "Fiche pays " + v.slice(5);
  if (/^ref-/.test(v)) return "Source citée : " + v.slice(4);
  return v;
}
function rank(el, L, lab, max) {
  L = L.slice(0, max || 12);
  if (!L.length) { $(el).innerHTML = `<li class="empty">Rien sur la période.</li>`; return; }
  const top = L[0][1];
  $(el).innerHTML = L.map(([k, n]) => `<li><span class="lab" title="${esc(lab ? lab(k) : k)}">${esc(lab ? lab(k) : k)}</span><span class="n">${nf(n)}</span><span class="bar"><i style="width:${Math.max(2, n / top * 100)}%"></i></span></li>`).join("");
}
function chart(L) {
  const W = 1000, H = 220, pad = 28, n = L.length, max = Math.max(1, ...L.map(([, j]) => j.visiteurs || 0));
  const bw = (W - pad) / n, step = Math.pow(10, Math.floor(Math.log10(max))), top = Math.ceil(max / step) * step;
  const y = v => H - 22 - (v / top) * (H - 40);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Visites par jour sur ${n} jours">`;
  [0, top / 2, top].forEach(v => { s += `<line x1="${pad}" x2="${W}" y1="${y(v)}" y2="${y(v)}"></line><text x="0" y="${y(v) + 4}">${nf(v)}</text>`; });
  L.forEach(([d, j], i) => {
    const v = j.visiteurs || 0, x = pad + i * bw + 1, h = H - 22 - y(v);
    s += `<rect class="b" x="${x}" y="${y(v)}" width="${Math.max(1, bw - 2)}" height="${Math.max(0, h)}" rx="2"><title>${new Date(d + "T12:00:00").toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" })} : ${nf(v)} visiteurs, ${nf(j.pages)} pages</title></rect>`;
    if (i === 0 || i === n - 1 || (n > 14 && i % Math.ceil(n / 6) === 0)) s += `<text x="${x}" y="${H - 4}">${new Date(d + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "short" })}</text>`;
  });
  $("chart").innerHTML = s + "</svg>";
}
function render() {
  const L = jours(P), Lp = jours(2 * P).slice(0, -P);
  if (!L.length) { $("tiles").innerHTML = `<p class="empty">Pas encore de statistiques : le robot passe chaque nuit après la mise en ligne.</p>`; return; }
  const v = somme(L, "visiteurs"), vp = somme(Lp, "visiteurs"), pages = somme(L, "pages"), vues = somme(L, "vues"), req = somme(L, "requetes"), rob = somme(L, "robots");
  const app = Object.fromEntries(fusion(L, "appareils")), appT = Object.values(app).reduce((a, b) => a + b, 0) || 1;
  const evo = vp ? (v - vp) / vp : null, hier = L[L.length - 1];
  $("tiles").innerHTML = [
    [nf(hier[1].visiteurs), `visiteurs le ${new Date(hier[0] + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long" })}`],
    [nf(v), `visites sur ${L.length} jours` + (evo != null ? ` <span class="${evo >= 0 ? "up" : "down"}">${evo >= 0 ? "+" : ""}${pct(evo)}</span> par rapport à la période précédente` : "")],
    [nf(pages + vues), "pages et fiches ouvertes"],
    [pct((app.mobile || 0) / appT), "des visiteurs sur téléphone"],
    [pct(req ? rob / req : 0), "des requêtes viennent de robots"],
  ].map(([b, t]) => `<div class="tile"><b>${b}</b><span>${t}</span></div>`).join("");
  chart(jours(Math.max(P, 30)));
  rank("vues", fusion(L, "vues_top"), label, 15);
  rank("refs", fusion(L, "referents"), null, 12);
  rank("navs", fusion(L, "navigateurs"), null, 6);
  rank("e404", fusion(L, "erreurs404"), null, 8);
  $("apps").innerHTML = `<dl class="kv">${["mobile", "ordinateur", "tablette"].map(k => `<dt>${k === "mobile" ? "Téléphone" : k === "ordinateur" ? "Ordinateur" : "Tablette"}</dt><dd>${pct((app[k] || 0) / appT)}</dd>`).join("")}</dl>`;
  const e5 = somme(L, "erreurs5xx"), st = Object.fromEntries(fusion(L, "statuts"));
  $("sante").innerHTML = `<dl class="kv"><dt>Erreurs du serveur (5xx)</dt><dd class="${e5 ? "ko" : "ok"}">${nf(e5)}</dd><dt>Requêtes réussies (2xx et 3xx)</dt><dd>${pct(((st["2xx"] || 0) + (st["3xx"] || 0)) / (req || 1))}</dd><dt>Données transférées</dt><dd>${nf(Math.round(somme(L, "octets") / 1048576))} Mo</dd></dl>`;
}
async function main() {
  const [stats, prod, veille] = await Promise.all([get("stats.json"), get("../data/produits.json"), get("../data/live/veille_etat.json")]);
  (prod || []).forEach(p => { NOMS[p.id] = p.n; });
  S = stats || { jours: {} };
  $("maj").textContent = stats && stats.maj ? `Mis à jour le ${new Date(stats.maj).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" })}` : "Le robot des statistiques n'est pas encore passé.";
  const V = Object.values(veille || {});
  $("robots").innerHTML = V.length ? `<table class="robots"><thead><tr><th scope="col">Source</th><th scope="col">État</th><th scope="col">Dernière lecture</th></tr></thead><tbody>${V.map(x => `<tr><td>${esc(x.nom)}</td><td class="${x.statut === "ok" ? "ok" : "ko"}">${esc(x.statut || "?")}</td><td>${esc(x.derniere || "")}</td></tr>`).join("")}</tbody></table>` : `<p class="empty">Pas encore d'état de la veille.</p>`;
  document.querySelectorAll("[data-p]").forEach(b => b.addEventListener("click", () => { P = +b.dataset.p; document.querySelectorAll("[data-p]").forEach(x => x.setAttribute("aria-pressed", x === b)); render(); }));
  render();
}
main();
})();
