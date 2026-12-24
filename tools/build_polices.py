#!/usr/bin/env python3
"""Copie les polices du site (Fira Sans, Fira Sans Condensed, Spectral) depuis les paquets @fontsource
et écrit site/assets/fonts/fonts.css. Le site n'appelle ainsi aucun serveur tiers (Google Fonts) :
pas de transfert d'adresse IP hors de notre hébergeur, et une politique de sécurité (CSP) stricte.

Usage : python3 tools/build_polices.py <dossier node_modules/@fontsource>
Polices sous licence SIL Open Font License 1.1 (fichier LICENCE copié à côté).
"""
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "assets" / "fonts"
# famille, paquet, [(graisse, style)]
JEU = [
    ("Fira Sans", "fira-sans", [(400, "normal"), (500, "normal"), (600, "normal"), (700, "normal"), (400, "italic")]),
    ("Fira Sans Condensed", "fira-sans-condensed", [(500, "normal"), (600, "normal"), (700, "normal")]),
    ("Spectral", "spectral", [(500, "normal"), (600, "normal"), (700, "normal"), (500, "italic")]),
]
SOUS = ["latin", "latin-ext"]


def plage(css, nom):
    m = re.search(r"/\* " + re.escape(nom) + r" \*/.*?unicode-range:\s*([^;]+);", css, re.S)
    return m.group(1).strip() if m else None


def main():
    src = pathlib.Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    regles = []
    for fam, pk, poids in JEU:
        for w, st in poids:
            css = (src / pk / f"{w}{'-italic' if st == 'italic' else ''}.css").read_text(encoding="utf-8")
            for s in SOUS:
                f = f"{pk}-{s}-{w}-{st}.woff2"
                shutil.copy(src / pk / "files" / f, OUT / f)
                ur = plage(css, f"{pk}-{s}-{w}-{st}")
                regles.append(f"@font-face{{font-family:'{fam}';font-style:{st};font-weight:{w};font-display:swap;"
                              f"src:url({f}) format('woff2');unicode-range:{ur}}}")
    lic = src / "fira-sans" / "LICENSE"
    if lic.exists():
        shutil.copy(lic, OUT / "LICENCE-OFL.txt")
    (OUT / "fonts.css").write_text("/* Polices servies par le site (SIL OFL 1.1), générées par tools/build_polices.py */\n" + "\n".join(regles) + "\n", encoding="utf-8")
    print(f"{len(regles)} déclarations, {len(list(OUT.glob('*.woff2')))} fichiers")


if __name__ == "__main__":
    main()
