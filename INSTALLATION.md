# Installer le projet chez soi, pas à pas

Ce guide fait tourner **tout le projet sur votre ordinateur** : la base de jeux (dans votre propre Supabase),
le site, et le workflow n8n. Suivez les étapes **dans l'ordre** : chacune a besoin de la précédente.
Comptez environ 1 h la première fois.

> 💡 **Mots utiles**
> - **Terminal** : la fenêtre où l'on tape des commandes. Mac : app « Terminal ». Linux : « Terminal ».
>   Windows : « PowerShell » (menu Démarrer → tapez PowerShell).
>   Les blocs gris de ce guide sont des commandes à copier-coller, puis touche Entrée.
>   Quand les commandes diffèrent selon le système, il y a un bloc **🍎🐧 Mac / Linux** et un bloc **🪟 Windows** :
>   ne lancez que celui de votre système.
> - **Dépôt** : le dossier du projet, stocké sur GitHub.
> - **Environnement virtuel (`.venv`)** : une « boîte » qui contient les bibliothèques Python du projet,
>   sans toucher au reste de votre ordinateur. On l'**active** à chaque nouveau terminal.
> - **Fichier `.env`** : un petit fichier texte qui contient vos réglages et vos mots de passe.
>   Il reste sur votre ordinateur et n'est **jamais** envoyé sur GitHub.

---

## Étape 0 : ce qu'il faut avant de commencer

**Comptes**
- [ ] GitHub : avoir accepté l'invitation au dépôt `tohugaby/game-night` (il est privé).
- [ ] [Supabase](https://supabase.com) : un compte gratuit.
- [ ] n8n : votre accès à l'instance fournie par Jedha.
- [ ] Une clé API OpenAI (pour l'IA du workflow).

**Logiciels** : Python 3.12 ou plus récent, et Git.

| Système | Installer | Vérifier |
|---|---|---|
| 🍎 Mac | `brew install python git` (avec [Homebrew](https://brew.sh)), ou les installeurs de [python.org](https://www.python.org/downloads/) et [git-scm.com](https://git-scm.com) | `python3 --version` et `git --version` |
| 🐧 Linux (Ubuntu, Debian) | `sudo apt update && sudo apt install python3 python3-venv python3-pip git` | `python3 --version` et `git --version` |
| 🪟 Windows | Installeurs de [python.org](https://www.python.org/downloads/) (**cochez « Add python.exe to PATH »**) et [git-scm.com](https://git-scm.com) | `python --version` et `git --version` |

**Fichiers partagés sur Discord**
- [ ] `games_export.csv.gz` : la base de jeux (environ 280 Mo, lien Google Drive).
- [ ] L'export du workflow n8n (fichier `.json`).

> 🪟 **Windows, une seule fois** : pour autoriser l'activation des environnements virtuels, lancez dans PowerShell
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` puis répondez `O` (ou `Y`).

---

## Étape 1 : récupérer le code

```bash
git clone https://github.com/tohugaby/game-night.git
cd game-night
```
Vous avez maintenant un dossier `game-night` avec tout le code. Les commandes suivantes partent de ce dossier.

---

## Étape 2 : créer votre base Supabase

1. Sur Supabase : **New project**. Choisissez un nom, une région en Europe, et un **mot de passe de base de données**.
   Notez-le bien : c'est lui qu'on utilisera partout (ce n'est pas votre mot de passe Supabase).
2. Attendez que le projet soit prêt (1 à 2 min).
3. Cliquez sur **Connect** (en haut), onglet **Connection string**, puis choisissez **Session pooler**.
   Copiez l'adresse. Elle ressemble à :
   ```
   postgresql://postgres.abcdefgh:[YOUR-PASSWORD]@aws-0-eu-west-3.pooler.supabase.com:5432/postgres
   ```
   Remplacez `[YOUR-PASSWORD]` par votre mot de passe de base. C'est votre **adresse de connexion**.

> ⚠️ Si votre mot de passe contient `@`, `:`, `/` ou `#`, il faut les remplacer dans l'adresse
> (`@` → `%40`, `:` → `%3A`, `/` → `%2F`, `#` → `%23`). Le plus simple : choisir un mot de passe
> avec seulement des lettres et des chiffres.

---

## Étape 3 : remonter la base de jeux

Un seul script fait tout, dans cet ordre :
1. il **exécute `rag/schema.sql`** sur votre base : création de la table `games`, de la table `vocabulary`
   (avec ses valeurs), des fonctions `search_games` et `find_games_by_name`, des index et de la sécurité (RLS) ;
2. il **copie les 31 918 jeux** et leurs embeddings depuis `games_export.csv.gz`.

Vous n'avez donc **pas** à lancer `schema.sql` vous-même dans Supabase. Aucune clé OpenAI n'est nécessaire.

1. Placez `games_export.csv.gz` dans le dossier `game-night/rag/`.
2. Dans le terminal, depuis le dossier `game-night` :

   **🍎🐧 Mac / Linux**
   ```bash
   cd rag
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   export DATABASE_URL="collez ici votre adresse de connexion"
   python import_games.py
   unset DATABASE_URL
   deactivate
   cd ..
   ```
   **🪟 Windows (PowerShell)**
   ```powershell
   cd rag
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   $env:DATABASE_URL="collez ici votre adresse de connexion"
   python import_games.py
   Remove-Item Env:DATABASE_URL
   deactivate
   cd ..
   ```
   - `unset` / `Remove-Item` **efface `DATABASE_URL` du terminal**. C'est important : cette adresse utilise le compte
     `postgres` (tous les droits). Si elle restait, le site la prendrait à la place de son `.env`, et rangerait
     ses propres tables dans votre base de jeux. Dans le doute, fermez le terminal et ouvrez-en un nouveau.
   - `deactivate` referme l'environnement virtuel de `rag/` : le site a le sien.
3. Comptez quelques minutes. Le script termine par : `Import terminé : 31918 jeux dont 31918 avec embedding.`
4. Vérification dans Supabase, menu **SQL Editor** :
   ```sql
   select count(*), count(embedding) from games;
   ```

---

## Étape 4 : créer le compte « lecture seule » du site

Le site n'a besoin que de lire deux choses : la liste des valeurs (`vocabulary`) et la recherche de noms de jeux.
On lui crée donc un compte qui ne peut rien faire d'autre.
Ce script doit passer **après** l'étape 3 : il donne des droits sur `vocabulary` et `find_games_by_name`,
qui doivent déjà exister.

> 📋 **Récapitulatif des scripts SQL, dans l'ordre**
> 1. `rag/schema.sql` : lancé automatiquement par `import_games.py` (étape 3).
> 2. `rag/create_site_reader.sql` : à lancer à la main dans le SQL Editor (cette étape).
> 3. `db/create_site_schema.sql` : seulement pour la version hébergée du site, pas en local.

1. Supabase → **SQL Editor** → **New query**.
2. Ouvrez `rag/create_site_reader.sql`, copiez son contenu, et remplacez `MOT_DE_PASSE`
   par un **nouveau** mot de passe (lettres et chiffres).
3. **Run**. Vous devez voir « Success ».
4. L'adresse de ce compte est la même que celle de l'étape 2, avec deux changements :
   `postgres.` devient `site_reader.`, et le mot de passe devient celui que vous venez de choisir :
   ```
   postgresql://site_reader.abcdefgh:NOUVEAU_MOT_DE_PASSE@aws-0-eu-west-3.pooler.supabase.com:5432/postgres
   ```

---

## Étape 5 : lancer le site

1. Dans le terminal, depuis le dossier `game-night` :

   **🍎🐧 Mac / Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   ```
   **🪟 Windows (PowerShell)**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env
   ```
2. Ouvrez le fichier `.env` avec un éditeur de texte (Mac : TextEdit ; Linux : `nano .env` ou l'éditeur de texte ;
   Windows : `notepad .env`) et modifiez ces lignes :
   ```
   N8N_WEBHOOK_URL=mock
   SUPABASE_DB_URL=l'adresse site_reader de l'étape 4
   ```
   Laissez `DATABASE_URL` vide : en local, le site range son archive dans un simple fichier (`db.sqlite3`).
   C'est pour ça qu'il n'y a **pas** de script SQL à lancer pour le site : `db/create_site_schema.sql` ne sert
   qu'à la version hébergée, quand les tables du site vont dans Supabase (voir le README, partie
   « Tables du site dans Supabase »).
   `mock` veut dire « réponse d'exemple » : on branchera n8n à l'étape 7.
3. Créez les tables du site et votre compte (mêmes commandes sur les trois systèmes) :
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```
4. Ouvrez http://127.0.0.1:8000 dans votre navigateur.

✅ **Test** : dans le formulaire, ouvrez les préférences d'un joueur et tapez « pand » dans une liste de jeux.
Si « Pandemic » apparaît, le site lit bien **votre** base.
(Si seuls une vingtaine de jeux sont proposés, le site n'arrive pas à joindre la base : revoir `SUPABASE_DB_URL`.)

Pour arrêter le site : `Ctrl + C` dans le terminal. Pour le relancer plus tard, depuis le dossier `game-night` :

| 🍎🐧 Mac / Linux | 🪟 Windows (PowerShell) |
|---|---|
| `source .venv/bin/activate` | `.venv\Scripts\Activate.ps1` |
| `python manage.py runserver` | `python manage.py runserver` |

---

## Étape 6 : importer le workflow n8n

1. Dans n8n : **Create workflow**, puis menu `⋯` en haut à droite → **Import from File** → choisissez le fichier `.json`.
2. **Changez le chemin du webhook** : ouvrez le nœud « 1. Webhook », champ *Path*, et mettez par exemple
   `game-night-votreprenom`. Deux workflows ne peuvent pas écouter la même adresse sur la même instance n8n.
3. **Reconnectez les clés** (elles ne sont pas incluses dans l'export, c'est voulu) :
   - **OpenAI** : dans le nœud IA, *Credential* → *Create new* → collez votre clé API.
   - **Postgres** : dans le nœud « Vocabulaire », *Credential* → *Create new* :
     - Host : la partie de l'adresse de l'étape 2 entre `@` et `:5432` (ex. `aws-0-eu-west-3.pooler.supabase.com`)
     - Database : `postgres` · Port : `5432` · SSL : *Require*
     - User : `postgres.abcdefgh` (la partie avant `:` dans l'adresse) · Password : votre mot de passe de base
     - Cliquez sur **Test** : vous devez voir « Connection tested successfully ».
     Réutilisez ensuite cette même connexion dans tous les nœuds Postgres.
4. **Save**.

✅ **Test** : cliquez sur **Execute workflow**. Les données de test épinglées sur le Webhook traversent les nœuds,
et chaque nœud doit afficher un résultat vert.

---

## Étape 7 : relier le site au workflow

1. Dans n8n, ouvrez le nœud Webhook et copiez la **Test URL**
   (ex. `https://n8n.jedha.co/webhook-test/game-night-votreprenom`).
2. Dans `.env`, remplacez `N8N_WEBHOOK_URL=mock` par cette adresse, puis relancez le site
   (`Ctrl + C`, puis `python manage.py runserver`).
3. Dans n8n, cliquez sur **Listen for test event** (la Test URL ne répond que pendant cette écoute).
4. Remplissez le formulaire du site et envoyez-le. Dans n8n, l'exécution apparaît nœud par nœud.

> Plus tard, une fois le workflow **activé** (interrupteur *Active*), utilisez plutôt la **Production URL**
> (`/webhook/` au lieu de `/webhook-test/`) : plus besoin de cliquer sur « Listen ».

---

## En cas de souci

| Ce que vous voyez | Ce qu'il faut faire |
|---|---|
| `command not found: python3` (Mac / Linux) | Python n'est pas installé : voir l'étape 0. |
| `python` n'est pas reconnu (Windows) | Réinstallez Python en cochant « Add python.exe to PATH », puis rouvrez PowerShell. |
| `Activate.ps1 cannot be loaded… running scripts is disabled` (Windows) | Lancez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (étape 0). |
| `ensurepip is not available` / `No module named venv` (Linux) | `sudo apt install python3-venv`. |
| `ModuleNotFoundError` | L'environnement virtuel n'est pas activé : voir les commandes d'activation (dans le bon dossier). |
| `password authentication failed` | Mauvais mot de passe dans l'adresse, ou caractère spécial non remplacé (voir étape 2). |
| `La table games n'est pas vide` | La base est déjà remplie. Pour tout recharger : `python import_games.py --replace`. |
| Le site ne propose qu'une vingtaine de jeux | `SUPABASE_DB_URL` est vide ou faux (étape 4). |
| « Impossible de joindre le workflow n8n » | Le workflow n'écoute pas : cliquez sur « Listen for test event », ou vérifiez l'URL dans `.env`. |
| n8n : « conflict with another webhook » | Un autre workflow utilise déjà ce chemin : changez le *Path* (étape 6). |

Une question ? Posez-la sur Discord, avec une capture d'écran du message d'erreur.
