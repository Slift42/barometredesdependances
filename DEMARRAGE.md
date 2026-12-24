# Démarrer le Baromètre des dépendances

Même méthode qu'Angor : VS Code, l'outil `gh` déjà connecté à ton compte GitHub, des robots GitHub Actions, `publier.bat` pour envoyer les changements.

Résultat : un dépôt **privé** `barometredesdependances` sur GitHub, le site visible sur ton PC, les données de gaz mises à jour chaque matin. La mise en ligne chez OVHcloud, le tableau de bord et la clé d'IA viennent ensuite (parties 5 à 9).

---

## 1. Tout lancer d'un coup (≈ 2 min)

Dans l'Explorateur Windows, ouvrir le dossier `barometredesdependances` et double-cliquer sur **`demarrer.bat`**.

Il fait, dans l'ordre :
1. installe les robots (`.github\workflows`) et les réglages VS Code (`.vscode`) à partir de `tools\` ;
2. vérifie que Git et `gh` sont installés et connectés ;
3. crée le dépôt Git local et le premier commit ;
4. crée le dépôt **privé** sur GitHub et y envoie le projet.

À la fin, il affiche l'adresse du dépôt. En cas d'erreur, il dit quoi faire ; sinon, copier le message à Claude.

> Pourquoi privé : les chiffres « ≈ » sont des estimations de travail. Le dépôt passera en public au lancement, ce qui sert le discours : la méthode est publique pour pouvoir être contestée.

## 2. Ouvrir dans VS Code et voir le site (≈ 2 min)

1. VS Code → **Fichier > Ouvrir le dossier…** → `barometredesdependances`.
2. Accepter l'installation des **extensions recommandées** (Live Server, Python, GitHub Actions).
3. Cliquer sur **Go Live** en bas à droite : le site s'ouvre sur `http://127.0.0.1:5600` et se recharge à chaque modification.

Les fiches se modifient dans `site\data\produits.json` (format décrit dans le README).

## 3. Brancher le gaz en direct (≈ 5 min)

1. Créer un compte gratuit sur **https://agsi.gie.eu** (*Register*), puis copier la clé d'API affichée dans le profil.
2. Dans le terminal de VS Code (PowerShell), dans le dossier du projet :
   ```
   gh secret set AGSI_API_KEY
   ```
   Coller la clé (elle reste invisible), Entrée.
3. Premier lancement du robot :
   ```
   gh workflow run collecte.yml
   ```
   Suivi : github.com → dépôt → onglet **Actions**. Coche verte = réussi. Le robot repasse ensuite chaque matin vers 9 h.
4. Double-cliquer sur **`publier.bat`** pour récupérer sur le PC les données enregistrées par le robot.

## 3 bis. Résumés automatiques des actus (facultatif)

Le robot de veille lit chaque matin des flux de presse et d'instituts et garde les articles qui touchent un des 100 produits. Ils apparaissent dans « Actus » avec la mention **à vérifier**.
Pour qu'il ajoute une phrase de résumé (comme sur Angor), donner une clé d'API Anthropic :
```
gh secret set ANTHROPIC_API_KEY
```
Au plus 12 résumés par jour. Sans clé, la veille fonctionne quand même, sans résumé.

## 4. Travailler au quotidien

Claude modifie les fichiers sur ton PC → tu vérifies dans le navigateur (Go Live) → double-clic sur **`publier.bat`**.

`publier.bat` récupère d'abord ce que le robot a enregistré en ligne, puis envoie tes changements.

---

## 5. Acheter le domaine et l'hébergement chez OVHcloud (≈ 20 min)

Le site est hébergé en France, chez OVHcloud : c'est cohérent avec ce qu'il défend. Il n'appelle aucun service tiers (polices comprises).

1. **Vérifier le nom** sur data.inpi.fr : aucune marque « baromètre des dépendances ».
2. **Commander** sur ovhcloud.com → *Hébergement web* → formule **Performance** (la seule avec le CDN, qui encaisse les pics de trafic) ou **Pro** pour commencer petit. Pendant la commande, ajouter le domaine `barometredesdependances.com` (offert la première année), puis commander aussi `barometredesdependances.fr`, pour que personne ne le prenne.
3. **Protéger le compte et le domaine** :
   - *Mon compte → Sécurité* : activer la **double authentification** ;
   - *Noms de domaine → barometredesdependances.com → Général* : activer **DNSSEC** et la **protection contre le transfert**. Même chose pour le `.fr`.
4. **Rattacher les adresses** : *Hébergements → (votre hébergement) → Multisite*. Vérifier que `barometredesdependances.com` et `www.barometredesdependances.com` pointent vers le dossier `www`, avec **SSL** coché ; ajouter de même `barometredesdependances.fr` et son `www` (le site les redirige tout seul vers le `.com`). Formule Performance : cocher aussi **CDN** sur chaque ligne.
5. *Hébergement → Général → Certificat SSL* : vérifier qu'il est **actif** (Let's Encrypt, gratuit). Sinon, cliquer sur *Commander un certificat SSL* et choisir le gratuit.
6. *Hébergement → onglet FTP-SSH* : noter le **serveur FTP** (`ftp.clusterXXX.hosting.ovh.net`) et l'**identifiant**, choisir un mot de passe (bouton *Changer le mot de passe*), puis activer **SFTP** (case SFTP, ou *Modifier → FTP et SFTP* selon la formule).
7. *Hébergement → Statistiques et logs → Administration des utilisateurs → Créer un nouvel utilisateur* : par exemple `robotstats`, avec un mot de passe à part. Cliquer ensuite sur le lien des **logs** : noter l'adresse affichée.

## 6. Brancher les robots sur OVHcloud (≈ 10 min)

Les mots de passe ne vont **que** dans les secrets GitHub : jamais dans un fichier du projet. Dans le terminal de VS Code :
```
gh secret set OVH_SFTP_HOST          (ftp.clusterXXX.hosting.ovh.net)
gh secret set OVH_SFTP_USER          (identifiant FTP)
gh secret set OVH_SFTP_PASSWORD
gh secret set ADMIN_USER             (votre identifiant pour /admin)
gh secret set ADMIN_PASSWORD         (long : 20 caractères ou plus)
gh secret set CONSULTATION_USER      (identifiant partagé avec le comité pendant la consultation)
gh secret set CONSULTATION_PASSWORD
gh secret set OVH_LOGS_USER          (robotstats)
gh secret set OVH_LOGS_PASSWORD
```
Puis les réglages (non secrets) :
```
gh variable set OVH_LOGS_URL --body "https://logs.clusterXXX.hosting.ovh.net/barometredesdependances.com/logs/logs-{mm}-{aaaa}/barometredesdependances.com-{jj}-{mm}-{aaaa}.log.gz"
gh variable set ACCES_PRIVE --body oui
gh variable set PUBLICATION --body oui
```
> `OVH_LOGS_URL` : remplacer `XXX` par le numéro de votre cluster. Pour vérifier le modèle, ouvrir l'adresse des logs (étape 5.7), descendre jusqu'au fichier d'un jour, copier son adresse et y remplacer le jour, le mois et l'année par `{jj}`, `{mm}` et `{aaaa}`. Si elle diffère, copier l'adresse à Claude.

Ensuite :
1. github.com → dépôt → **Settings → Actions → General → Workflow permissions** : cocher *Read and write permissions* et *Allow GitHub Actions to create and approve pull requests* → **Save**.
2. Double-cliquer sur **`demarrer.bat`** : il installe les cinq robots (collecte, publication, statistiques, propositions de l'IA, sentinelle).
3. Premier envoi : `gh workflow run publication.yml`, puis suivre l'onglet **Actions**.
4. Ouvrir `https://barometredesdependances.com` : le navigateur demande l'identifiant de **consultation**. C'est voulu : tant que `ACCES_PRIVE` vaut `oui`, seul le comité voit le site.
5. Le tableau de bord est à l'adresse `https://barometredesdependances.com/admin/` (identifiant `ADMIN_USER`). Il se remplit à partir du lendemain : le robot des statistiques passe chaque nuit.

## 7. La clé d'IA : des propositions, jamais de publication automatique

1. Sur **console.anthropic.com** : *API keys → Create key*. Dans *Limits*, fixer un **plafond mensuel** (quelques euros suffisent).
2. `gh secret set ANTHROPIC_API_KEY` et coller la clé.

Chaque matin, après la veille, l'IA lit au plus six articles détectés. Elle ne garde une proposition que si sa citation figure **mot pour mot** dans l'article, et, pour un chiffre, si ce chiffre est dans la citation. Elle ouvre alors une demande de modification sur GitHub (courriel de GitHub à l'appui) :
- **Pull requests → « Propositions de l'IA du … »** : lire le compte rendu et les articles ;
- onglet **Files changed** : voir exactement ce qui changerait ;
- **Merge** pour accepter (le site se met à jour), **Close** pour refuser. On peut aussi demander à Claude de reprendre une proposition.

## 8. Le jour du lancement

```
gh variable set ACCES_PRIVE --body non
gh variable set LANCEMENT --body oui
```
Le robot retire alors le `noindex` et ouvre `robots.txt`. Demander à Claude de retirer le bandeau « version de travail » et, si le comité le souhaite, `gh repo edit --visibility public --accept-visibility-change-consequences` (la méthode devient publique, donc contestable : c'est le but). Puis **`publier.bat`**.

## 9. Ce qui protège le site

- **Un site statique** : ni base de données ni code qui tourne sur le serveur, donc presque rien à attaquer.
- **OVHcloud** : protection anti-DDoS incluse, pare-feu applicatif, sauvegardes quotidiennes gardées 30 jours ; **CDN** avec la formule Performance.
- **HTTPS obligatoire**, en-têtes de sécurité stricts (CSP, HSTS, anti-iframe), aucun appel à un serveur tiers : réglés dans `site/.htaccess`.
- **Sentinelle** : toutes les 15 minutes, un robot vérifie que le site répond. Sinon, il ouvre une alerte « panne » sur GitHub (vous recevez un courriel), et la referme quand le site revient. Il surveille aussi l'expiration du certificat.
- **Dependabot** met à jour les briques des robots chaque mois.
- **À faire de votre côté** : double authentification sur OVHcloud, GitHub et Anthropic ; mots de passe longs et différents, gardés dans un gestionnaire ; ne jamais coller un mot de passe dans un fichier du projet.
- **Plan B** : si OVHcloud tombait longtemps, le dossier `site/` peut être servi en dix minutes par un autre hébergeur. Demander à Claude.

---

## Mettre à jour les robots

Quand Claude modifie un fichier `tools\github-actions-*.yml` ou `tools\vscode-*.json`, relancer simplement **`demarrer.bat`** : il recopie tout et envoie la nouvelle version, sans rien recréer.
