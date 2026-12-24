#!/usr/bin/env python3
"""Prépare le dossier envoyé chez OVH (lancé par le robot de publication, jamais sur le PC).

- copie site/ dans build/ ;
- remplace « ?v=dev » par le numéro du commit, pour que les navigateurs prennent la nouvelle version ;
- protège /admin par un mot de passe (fichiers .htaccess et .htpasswd générés à partir des secrets GitHub) ;
- phase de consultation (variable ACCES_PRIVE = oui) : tout le site demande un mot de passe ;
- jour du lancement (variable LANCEMENT = oui) : retire le « noindex » et ouvre robots.txt.

Variables d'environnement : OVH_SFTP_USER (identifiant FTP principal), OVH_CHEMIN (dossier absolu du site
sur l'hébergement, par défaut /home/<identifiant>/www), ADMIN_USER, ADMIN_PASSWORD, ACCES_PRIVE,
CONSULTATION_USER, CONSULTATION_PASSWORD, LANCEMENT, GITHUB_SHA.
Aucun mot de passe n'est écrit dans le dépôt : seulement dans build/, qui n'est jamais commité.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE, BUILD = ROOT / "site", ROOT / "build"


def htpasswd(user, pwd):
    """Ligne bcrypt (« $2y$ »), comme le recommande le guide OVHcloud ; outil apache2-utils."""
    out = subprocess.run(["htpasswd", "-nbB", "-C", "10", user, pwd], check=True, capture_output=True, text=True).stdout
    return out.strip() + "\n"


def bloc_auth(nom, fichier):
    return f'AuthName "{nom}"\nAuthType Basic\nAuthUserFile "{fichier}"\nRequire valid-user\n'


def main():
    env = os.environ.get
    if BUILD.exists():
        shutil.rmtree(BUILD)
    shutil.copytree(SITE, BUILD)
    version = (env("GITHUB_SHA") or "local")[:8]

    idx = BUILD / "index.html"
    html = idx.read_text(encoding="utf-8").replace("?v=dev", f"?v={version}")
    if env("LANCEMENT") == "oui":
        html = re.sub(r"\n<!-- Phase de travail[^\n]*-->\n<meta name=\"robots\" content=\"noindex, nofollow\">", "", html)
        (BUILD / "robots.txt").write_text("User-agent: *\nAllow: /\nDisallow: /admin/\n", encoding="utf-8")
        print("Lancement : noindex retiré, robots.txt ouvert.")
    idx.write_text(html, encoding="utf-8")

    user = env("OVH_SFTP_USER")
    chemin = (env("OVH_CHEMIN") or (f"/home/{user}/www" if user else "")).rstrip("/")
    if not chemin:
        print("OVH_SFTP_USER manquant : impossible de protéger /admin.", file=sys.stderr)
        return 1

    # /admin : toujours protégé ; sans mot de passe défini, il est fermé à tous
    adm = BUILD / "admin"
    adm.mkdir(exist_ok=True)
    if env("ADMIN_USER") and env("ADMIN_PASSWORD"):
        (adm / ".htpasswd").write_text(htpasswd(env("ADMIN_USER"), env("ADMIN_PASSWORD")), encoding="utf-8")
        regle = bloc_auth("Tableau de bord - Barometre des dependances", f"{chemin}/admin/.htpasswd")
    else:
        regle = "Require all denied\n"
        print("ADMIN_USER ou ADMIN_PASSWORD absent : /admin reste fermé.")
    (adm / ".htaccess").write_text(
        "# Généré par tools/preparer_envoi.py\n" + regle +
        '<IfModule mod_headers.c>\n  Header always set X-Robots-Tag "noindex, nofollow"\n  Header set Cache-Control "no-store"\n</IfModule>\n',
        encoding="utf-8")

    # phase de consultation : tout le site derrière un mot de passe
    if env("ACCES_PRIVE") == "oui":
        u, p = env("CONSULTATION_USER"), env("CONSULTATION_PASSWORD")
        if not (u and p):
            print("ACCES_PRIVE = oui mais CONSULTATION_USER ou CONSULTATION_PASSWORD manquant.", file=sys.stderr)
            return 1
        (BUILD / ".htpasswd-consultation").write_text(htpasswd(u, p), encoding="utf-8")
        ht = BUILD / ".htaccess"
        ht.write_text("# Phase de consultation : accès réservé\n" +
                      bloc_auth("Barometre des dependances - consultation", f"{chemin}/.htpasswd-consultation") +
                      "\n" + ht.read_text(encoding="utf-8"), encoding="utf-8")
        print("Consultation : le site entier demande un mot de passe.")

    n = sum(1 for _ in BUILD.rglob("*") if _.is_file())
    print(f"build/ prêt : {n} fichiers, version {version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
