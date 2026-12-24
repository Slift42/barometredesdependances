#!/usr/bin/env python3
"""Assemble une version autonome (un seul fichier HTML) du site pour l'aperçu.

Usage : python3 tools/build_artifact.py [sortie.html]
Le CSS, le JS et toutes les données JSON sont intégrés ; le fichier s'ouvre sans serveur.
"""
import base64
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
FILES = ["meta", "produits", "matrice", "atouts", "sources", "propositions", "bibliographie", "kii", "europe", "allies", "strategies",
         "chaines", "actus", "echeances", "zoom_armees", "carte", "partenaires", "pays", "communs"]
LIVE = ["gaz", "electricite", "actus_auto", "veille_etat", "sources_etat"]


def between(text, start, end):
    i, j = text.index(start), text.index(end)
    return text[i + len(start):j]


def main():
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "barometre-dependances.html"
    html = (SITE / "index.html").read_text(encoding="utf-8")
    title = re.search(r"<title>.*?</title>", html, re.S).group(0)
    # les polices locales sont intégrées en base64 (sous-ensemble latin seulement, pour alléger l'aperçu)
    fonts = SITE / "assets" / "fonts"
    polices = []
    for regle in (fonts / "fonts.css").read_text(encoding="utf-8").splitlines():
        m = re.search(r"url\(([^)]+)\)", regle)
        if not m or "latin-ext" in m.group(1):
            continue
        b64 = base64.b64encode((fonts / m.group(1)).read_bytes()).decode()
        polices.append(regle.replace(m.group(0), f"url(data:font/woff2;base64,{b64})"))
    head = "<style>\n" + "\n".join(polices) + "\n</style>"
    body = between(html, "<!--BODY-START-->", "<!--BODY-END-->").strip()
    css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")
    js = (SITE / "assets" / "app.js").read_text(encoding="utf-8")
    flags = (SITE / "assets" / "flags.js").read_text(encoding="utf-8").replace("</", "<\\/")

    data = {f: json.loads((SITE / "data" / f"{f}.json").read_text(encoding="utf-8")) for f in FILES}
    data["live"] = {}
    for f in LIVE:  # données collectées par les robots, si elles existent déjà
        chemin = SITE / "data" / "live" / f"{f}.json"
        if chemin.exists():
            data["live"][f] = json.loads(chemin.read_text(encoding="utf-8"))
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    page = "\n".join([
        title, head, f"<style>\n{css}</style>", body,
        f"<script>window.BD_DATA = {payload};</script>",
        f"<script>\n{flags}</script>",
        f"<script>\n{js}</script>",
    ])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"{out} ({len(page) // 1024} Ko)")


if __name__ == "__main__":
    main()
