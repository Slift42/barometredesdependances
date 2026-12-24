#!/usr/bin/env python3
"""Statistiques d'audience à partir des journaux bruts de l'hébergement OVHcloud.

Le robot télécharge, pour chaque jour pas encore traité (au plus 10 jours en arrière), le journal
web du site, en compte les visites et les pages vues, puis met à jour le fichier stats.json
du tableau de bord (/admin), qui vit sur le serveur et jamais dans le dépôt public.

Vie privée : aucune adresse IP n'est conservée. Un visiteur est compté par jour à partir d'une
empreinte (IP + navigateur) salée par un nombre aléatoire tiré à chaque passage, puis oubliée.
Pas de cookie, pas de service tiers ; le réglage « ne pas suivre » est respecté côté navigateur.

Variables : OVH_LOGS_URL (modèle d'adresse du journal, avec {jj}, {mm}, {aaaa}),
OVH_LOGS_USER, OVH_LOGS_PASSWORD (utilisateur créé dans « Statistiques et logs »),
STATS_FICHIER (chemin local de stats.json, par défaut build-stats/stats.json).
"""
import base64
import collections
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
FICHIER = pathlib.Path(os.environ.get("STATS_FICHIER", ROOT / "build-stats" / "stats.json"))
DOMAINE = "barometredesdependances.com"
GARDER_JOURS = 400

LIGNE = re.compile(r'(?P<ip>[0-9a-fA-F:.]+) \S+ \S+ \[(?P<t>[^\]]+)\] "(?P<m>[A-Z]+) (?P<u>\S+)[^"]*" (?P<s>\d{3}) (?P<o>\d+|-)(?: "(?P<r>[^"]*)" "(?P<a>[^"]*)")?')
ROBOT = re.compile(r"bot|crawl|spider|slurp|curl|wget|python|httpx|go-http|java/|headless|monitor|uptime|scan|preview|facebookexternalhit|feedfetcher|lighthouse|pingdom|axios|node-fetch|libwww|okhttp", re.I)
PAGE = {"/", "/index.html"}


def appareil(ua):
    if re.search(r"ipad|tablet", ua, re.I):
        return "tablette"
    if re.search(r"mobi|iphone|android", ua, re.I):
        return "mobile"
    return "ordinateur"


def navigateur(ua):
    for nom, motif in (("Edge", r"Edg/"), ("Opera", r"OPR/"), ("Samsung", r"SamsungBrowser"), ("Firefox", r"Firefox/"),
                       ("Chrome", r"Chrome/"), ("Safari", r"Safari/")):
        if re.search(motif, ua):
            return nom
    return "Autre"


def telecharger(jour):
    modele = os.environ.get("OVH_LOGS_URL", "")
    if not modele:
        raise SystemExit("OVH_LOGS_URL manquant.")
    url = modele.format(jj=f"{jour.day:02d}", mm=f"{jour.month:02d}", aaaa=jour.year)
    jeton = base64.b64encode(f"{os.environ.get('OVH_LOGS_USER', '')}:{os.environ.get('OVH_LOGS_PASSWORD', '')}".encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": "Basic " + jeton, "User-Agent": "barometre-stats"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            brut = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return gzip.decompress(brut) if brut[:2] == b"\x1f\x8b" else brut


def analyser(texte, sel):
    J = {"requetes": 0, "octets": 0, "robots": 0, "pages": 0, "vues": 0, "erreurs5xx": 0}
    vis, app, nav = set(), collections.Counter(), collections.Counter()
    vues, refs, e404, statuts = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    for ligne in texte.decode("utf-8", "replace").splitlines():
        m = LIGNE.search(ligne)
        if not m:
            continue
        J["requetes"] += 1
        s, ua = int(m["s"]), m["a"] or ""
        J["octets"] += int(m["o"]) if m["o"] != "-" else 0
        statuts[f"{s // 100}xx"] += 1
        chemin = urllib.parse.urlsplit(m["u"])
        if ROBOT.search(ua) or not ua:
            J["robots"] += 1
            continue
        if s >= 500:
            J["erreurs5xx"] += 1
        if s == 404:
            e404[chemin.path[:80]] += 1
        est_page = m["m"] == "GET" and chemin.path in PAGE and s in (200, 304)
        est_vue = m["m"] == "GET" and chemin.path == "/p.gif"
        if not (est_page or est_vue):
            continue
        empreinte = hashlib.sha256(sel + m["ip"].encode() + b"|" + ua.encode()).hexdigest()[:16]
        if empreinte not in vis:
            vis.add(empreinte)
            app[appareil(ua)] += 1
            nav[navigateur(ua)] += 1
        if est_page:
            J["pages"] += 1
            hote = urllib.parse.urlsplit(m["r"] or "").hostname or ""
            if not hote:
                refs["(accès direct)"] += 1
            elif not hote.endswith(DOMAINE):
                refs[hote.removeprefix("www.")] += 1
        else:
            J["vues"] += 1
            v = urllib.parse.parse_qs(chemin.query).get("v", ["accueil"])[0][:60]
            vues[re.sub(r"[^\w\-]", "", v) or "accueil"] += 1
    J.update({"visiteurs": len(vis), "appareils": dict(app), "navigateurs": dict(nav), "vues_top": dict(vues.most_common(40)),
              "referents": dict(refs.most_common(30)), "erreurs404": dict(e404.most_common(15)), "statuts": dict(statuts)})
    return J


def main():
    try:
        stats = json.loads(FICHIER.read_text(encoding="utf-8"))
    except Exception:
        stats = {"jours": {}}
    jours = stats.setdefault("jours", {})
    hier = dt.date.today() - dt.timedelta(days=1)
    a_faire = [hier - dt.timedelta(days=i) for i in range(10)]
    a_faire = [j for j in sorted(a_faire) if j.isoformat() not in jours]
    sel = secrets.token_bytes(16)  # oublié à la fin du passage
    for j in a_faire:
        try:
            brut = telecharger(j)
        except Exception as e:
            print(f"✘ {j} : {e}", file=sys.stderr)
            continue
        if brut is None:
            print(f"· {j} : pas encore de journal")
            continue
        jours[j.isoformat()] = analyser(brut, sel)
        print(f"✔ {j} : {jours[j.isoformat()]['visiteurs']} visiteurs, {jours[j.isoformat()]['pages']} pages")
    for k in sorted(jours)[:-GARDER_JOURS]:
        del jours[k]
    stats["maj"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    FICHIER.parent.mkdir(parents=True, exist_ok=True)
    FICHIER.write_text(json.dumps(stats, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
