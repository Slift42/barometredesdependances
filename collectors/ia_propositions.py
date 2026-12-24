#!/usr/bin/env python3
"""Propositions de mise à jour rédigées par l'IA, toujours soumises à validation humaine.

Chaque jour, après la veille, le robot :
1. reprend les articles détectés (site/data/live/actus_auto.json) qu'il n'a pas encore examinés ;
2. télécharge chaque article et demande à Claude s'il apporte, pour un produit du baromètre,
   un chiffre nouveau (jours de tenue « d » ou part couverte « cov ») ou un fait qui mérite une actu vérifiée ;
3. ne garde une proposition que si la citation donnée par l'IA figure MOT POUR MOT dans l'article,
   et, pour un chiffre, si ce chiffre figure dans la citation ;
4. applique les propositions retenues aux fichiers de données et écrit un compte rendu
   (build-propositions/rapport.md) ; le workflow en fait une demande de modification (pull request).

Rien n'est publié sans qu'un humain fusionne la demande. Une proposition rejetée se ferme sans effet.

Variables : ANTHROPIC_API_KEY (secret), IA_MODELE (défaut claude-sonnet-5-5), IA_MAX (défaut 6 articles par jour).
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.request

from commun import DATA, LIVE, ROOT, ecrire_json, http_get, lire_json

MODELE = os.environ.get("IA_MODELE", "claude-sonnet-5-5")
MAX = int(os.environ.get("IA_MAX", "6"))
VUS = LIVE / "ia_vus.json"
RAPPORT = ROOT / "build-propositions" / "rapport.md"


def texte_article(brut):
    t = brut.decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def norm(s):
    s = s.replace(" ", " ").replace(" ", " ").replace("’", "'").replace("«", '"').replace("»", '"').replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def demander(article, fiches):
    consigne = f"""Tu aides un baromètre public des dépendances de la France. Tu dois être d'une rigueur absolue :
un chiffre faux publié serait une faute grave. En cas de doute, réponds "rien".

Fiches du baromètre concernées (valeurs actuelles) :
{json.dumps(fiches, ensure_ascii=False, indent=1)}

« d » = nombre de jours que la France tiendrait sans importations ; « cov » = part des besoins français couverte par la production nationale, en %.

Article (titre, source, date, texte) :
{json.dumps(article, ensure_ascii=False)}

Réponds UNIQUEMENT par un objet JSON, sans autre texte :
{{"type": "chiffre" | "actu" | "rien",
  "produit": "<identifiant de la fiche>",
  "champ": "d" | "cov" | null,
  "valeur": <nombre> | null,
  "citation": "<phrase copiée MOT POUR MOT dans le texte de l'article, 200 caractères au plus>",
  "citation_fr": "<traduction française si l'article n'est pas en français, sinon chaîne vide>",
  "resume": "<deux phrases en français simple : ce que dit l'article et ce que cela change pour la France>",
  "effet": "aggrave" | "ameliore" | "surveille"}}

Règles :
- "chiffre" seulement si l'article donne explicitement, pour la France, le nombre de jours de stock ou la part couverte de CE produit, et que ce chiffre diffère de la valeur actuelle. Jamais un chiffre mondial, européen ou d'un autre pays.
- "actu" si l'article rapporte un fait daté (décision, restriction, accord, fermeture d'usine, investissement) qui change la dépendance de la France pour ce produit.
- "rien" dans tous les autres cas.
- La citation doit être recopiée à l'identique, ponctuation comprise."""
    corps = json.dumps({"model": MODELE, "max_tokens": 700, "messages": [{"role": "user", "content": consigne}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=corps, headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        rep = json.load(r)
    txt = "".join(b.get("text", "") for b in rep.get("content", []))
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0)) if m else {"type": "rien"}


def chiffre_present(valeur, citation):
    v = float(valeur)
    formes = {f"{v:g}", f"{v:g}".replace(".", ","), str(int(v)) if v.is_integer() else ""}
    return any(f and re.search(r"(?<![\d,.])" + re.escape(f) + r"(?![\d])", citation) for f in formes)


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Pas de clé ANTHROPIC_API_KEY : aucune proposition.")
        return 0
    produits = lire_json(DATA / "produits.json", [])
    P = {p["id"]: p for p in produits}
    biblio = lire_json(DATA / "bibliographie.json", [])
    actus = lire_json(DATA / "actus.json", [])
    vus = set(lire_json(VUS, []))
    items = [a for a in lire_json(LIVE / "actus_auto.json", {}).get("items", []) if a["id"] not in vus][:MAX]
    retenues, ecartees = [], []

    for a in items:
        vus.add(a["id"])
        try:
            code, brut = http_get(a["url"], timeout=25, tries=1)
            corps = texte_article(brut)[:16000] if code == 200 else ""
        except Exception:
            corps = ""
        if len(corps) < 400:
            ecartees.append((a, "article illisible (accès payant ou page vide)"))
            continue
        fiches = [{"id": pid, "nom": P[pid]["n"], "d": P[pid].get("d"), "cov": P[pid].get("cov"), "nature": P[pid].get("k"), "source": P[pid].get("src")}
                  for pid in a.get("produits", [])[:3] if pid in P]
        if not fiches:
            continue
        try:
            r = demander({"titre": a["titre"], "source": a.get("source"), "date": a.get("d"), "url": a["url"], "texte": corps}, fiches)
        except Exception as e:
            ecartees.append((a, f"appel IA impossible : {e}"))
            continue
        t, pid, cit = r.get("type"), r.get("produit"), (r.get("citation") or "").strip()
        if t not in ("chiffre", "actu") or pid not in P:
            continue
        if not cit or norm(cit) not in norm(corps):
            ecartees.append((a, "la citation proposée ne figure pas mot pour mot dans l'article"))
            continue
        if t == "chiffre" and (r.get("champ") not in ("d", "cov") or r.get("valeur") is None or not chiffre_present(r["valeur"], cit)):
            t = "actu"  # le chiffre n'est pas prouvé : on ne garde que l'actu
        retenues.append((a, r | {"type": t, "citation": cit}))

    ids_bib = {b["id"] for b in biblio}
    lignes = []
    for a, r in retenues:
        pid, ref = r["produit"], "auto-" + hashlib.sha1(a["url"].encode()).hexdigest()[:8]
        if ref not in ids_bib:
            biblio.append({"id": ref, "type": "presse", "auteur": a.get("source") or "Presse", "date": a.get("d"), "titre": a["titre"],
                           "url": a["url"], "apport": r.get("resume", "")[:300]})
            ids_bib.add(ref)
        cit = r["citation"][:125]
        preuve = {"ref": ref, "loc": "article", "cit": cit} | ({"fr": r["citation_fr"][:200]} if r.get("citation_fr") else {})
        if r["type"] == "chiffre":
            p, champ = P[pid], r["champ"]
            ancien = p.get(champ)
            p[champ] = int(r["valeur"]) if float(r["valeur"]).is_integer() else r["valeur"]
            p.setdefault("preuves", []).insert(0, preuve)
            p["src_i"] = 0
            lignes.append(f"### {p['n']} : {champ} {ancien} → {p[champ]}\n\n- Article : [{a['titre']}]({a['url']}) ({a.get('source')}, {a.get('d')})\n"
                          f"- Citation vérifiée mot pour mot : « {r['citation']} »" + (f"\n- Traduction : {r['citation_fr']}" if r.get("citation_fr") else "") +
                          f"\n- Ce que cela change : {r.get('resume', '')}\n- **À vérifier avant de fusionner** : la nature du chiffre (`k`), la source (`src`) et la méthode.\n")
        else:
            actus.insert(0, {"d": a.get("d"), "titre": a["titre"], "texte": r.get("resume", ""), "produits": [pid],
                             "effet": r.get("effet") if r.get("effet") in ("aggrave", "ameliore", "surveille") else "surveille", "refs": [ref]})
            lignes.append(f"### Actu vérifiée proposée : {P[pid]['n']}\n\n- Article : [{a['titre']}]({a['url']}) ({a.get('source')}, {a.get('d')})\n"
                          f"- Citation vérifiée mot pour mot : « {r['citation']} »\n- Texte proposé : {r.get('resume', '')}\n")

    ecrire_json(VUS, sorted(vus)[-2000:])
    if retenues:
        ecrire_json(DATA / "produits.json", produits)
        ecrire_json(DATA / "bibliographie.json", biblio)
        ecrire_json(DATA / "actus.json", actus)
    RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    corps = [f"Propositions rédigées par l'IA ({MODELE}) le {dt.date.today().isoformat()}, à partir de {len(items)} articles détectés par la veille.",
             "", "Chaque citation a été retrouvée mot pour mot dans l'article. **Lisez l'article avant de fusionner.** Pour refuser, fermez la demande, ou supprimez une ligne du changement.", ""]
    corps += lignes or ["Aucune proposition retenue aujourd'hui."]
    if ecartees:
        corps += ["", "<details><summary>Articles écartés</summary>", ""] + [f"- [{a['titre']}]({a['url']}) : {why}" for a, why in ecartees] + ["", "</details>"]
    RAPPORT.write_text("\n".join(corps) + "\n", encoding="utf-8")
    print(f"{len(retenues)} proposition(s), {len(ecartees)} article(s) écarté(s).")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"propositions={len(retenues)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
