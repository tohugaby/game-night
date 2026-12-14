# Installer le projet chez soi, pas à pas

Ce guide fait tourner **tout le projet sur votre ordinateur** : la base de jeux (dans votre propre Supabase),
le site, et le workflow n8n. Suivez les étapes **dans l'ordre** : chacune a besoin de la précédente.
Comptez environ 1 h la première fois.

> 🔄 **Projet déjà installé ?** Allez directement à [Mettre à jour une installation existante](#mettre-à-jour-une-installation-existante).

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
- [ ] La clé IA fournie par Jedha (proxy LiteLLM `https://litellm.jedha.co`, compatible OpenAI) pour les nœuds IA du workflow.

**Logiciels** : Python 3.12 ou plus récent, et Git.

| Système | Installer | Vérifier |
|---|---|---|
| 🍎 Mac | `brew install python git` (avec [Homebrew](https://brew.sh)), ou les installeurs de [python.org](https://www.python.org/downloads/) et [git-scm.com](https://git-scm.com) | `python3 --version` et `git --version` |
| 🐧 Linux (Ubuntu, Debian) | `sudo apt update && sudo apt install python3 python3-venv python3-pip git` | `python3 --version` et `git --version` |
| 🪟 Windows | Installeurs de [python.org](https://www.python.org/downloads/) (**cochez « Add python.exe to PATH »**) et [git-scm.com](https://git-scm.com) | `python --version` et `git --version` |

**Fichier partagé sur Discord**
- [ ] `games_export.csv.gz` : la base de jeux (environ 280 Mo, lien Google Drive).

L'export du workflow n8n est dans le dépôt : `n8n/workflow_game_night.json`.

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
> 3. `n8n/etape9a_table_game_nights.sql` : table où le workflow enregistre chaque soirée (étape 6).
> 4. `db/create_site_schema.sql` : seulement pour la version hébergée du site, pas en local.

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
   python manage.py collectstatic --noinput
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

1. Supabase → **SQL Editor** : lancez le contenu de `n8n/etape9a_table_game_nights.sql` (table `game_nights`,
   où le workflow enregistre chaque soirée). Relancer ce script ne casse rien.
2. Dans n8n : **Create workflow**, puis menu `⋯` en haut à droite → **Import from File** → choisissez
   `n8n/workflow_game_night.json`.
3. **Changez le chemin du webhook** : ouvrez le nœud « 1a. Réception de la soirée », champ *Path*, et mettez par exemple
   `game-night-votreprenom`. Deux workflows ne peuvent pas écouter la même adresse sur la même instance n8n.
4. **Reconnectez les clés** (elles ne sont pas incluses dans l'export, c'est voulu) :
   - **Jeton du webhook** : nœud « 1a. Réception de la soirée », *Authentication* = **Header Auth**,
     *Credential* → *Create new* : Name `X-Webhook-Token`, Value = un jeton généré par
     `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Gardez-le : il ira dans `.env` à l'étape 7.
   - **IA (OpenAI)** : dans le nœud « 2a. IA : profil depuis le texte », *Credential* → *Create new* : la clé fournie
     par Jedha, et la *Base URL* du proxy LiteLLM (`https://litellm.jedha.co/v1`). Les modèles s'écrivent
     avec le préfixe `openai/` (`openai/gpt-4o-mini`, `openai/text-embedding-3-small`).
     Réutilisez cette credential dans 3b, 5a et 8a.
   - **Postgres** : dans le nœud « 1b. Lecture du vocabulaire », *Credential* → *Create new* :
     - Host : la partie de l'adresse de l'étape 2 entre `@` et `:5432` (ex. `aws-0-eu-west-3.pooler.supabase.com`)
     - Database : `postgres` · Port : `5432` · SSL : *Require*
     - User : `postgres.abcdefgh` (la partie avant `:` dans l'adresse) · Password : votre mot de passe de base
     - Cliquez sur **Test** : vous devez voir « Connection tested successfully ».
     Réutilisez ensuite cette même connexion dans tous les nœuds Postgres (3c, 4b, 7a, 9a).
     Le nœud « 1b. Lecture du vocabulaire » peut aussi utiliser le compte `site_reader` de l'étape 4 (lecture seule suffit).
5. **Save**.

✅ **Test** : cliquez sur **Execute workflow**. Les données de test épinglées sur le Webhook traversent les nœuds,
et chaque nœud doit afficher un résultat vert.

---

## Étape 7 : relier le site au workflow

1. Dans n8n, ouvrez le nœud Webhook et copiez la **Test URL**
   (ex. `https://n8n.jedha.co/webhook-test/game-night-votreprenom`).
2. Dans `.env`, remplacez `N8N_WEBHOOK_URL=mock` par cette adresse, et mettez le jeton de l'étape 6 dans
   `N8N_WEBHOOK_TOKEN=`. Relancez le site (`Ctrl + C`, puis `python manage.py runserver`).
3. Dans n8n, cliquez sur **Listen for test event** (la Test URL ne répond que pendant cette écoute).
4. Remplissez le formulaire du site (ou cliquez sur « Scénario de démo ») et envoyez-le.
   Le site ouvre la page de la soirée, les dés roulent pendant la préparation ; dans n8n, l'exécution apparaît nœud par nœud.

> Plus tard, une fois le workflow **activé** (interrupteur *Active*), utilisez plutôt la **Production URL**
> (`/webhook/` au lieu de `/webhook-test/`) : plus besoin de cliquer sur « Listen ».

---

## Mettre à jour une installation existante

À faire quand l'équipe annonce une nouvelle version sur Discord. Commencez par **arrêter le site** (`Ctrl + C`).
Toutes les commandes partent du dossier `game-night`.

### 1. Le site (à chaque mise à jour)

**🪟 Windows (PowerShell)**
```powershell
cd game-night                          # le dossier du projet
git switch main                        # revenir sur la branche principale
git pull                               # récupérer la nouvelle version
.venv\Scripts\Activate.ps1             # activer l'environnement virtuel du site
pip install -r requirements.txt        # installer les nouvelles bibliothèques, s'il y en a
python manage.py migrate               # mettre à jour les tables du site (archive)
python manage.py collectstatic --noinput  # rassembler les fichiers statiques (CSS, JS, dés 3D)
python manage.py runserver             # relancer le site
```

**🐧 Linux**
```bash
cd game-night
git switch main
git pull
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py runserver
```

**🍎 macOS**
```bash
cd game-night
git switch main
git pull
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py runserver
```

- `git pull` refuse de continuer ? Vous avez modifié un fichier suivi par git. `git status` le montre ;
  `git stash` met vos changements de côté, `git stash pop` les remet après le `pull`.
- Nouveaux réglages : comparez votre `.env` à `.env.example` (mêmes commandes sur les trois systèmes) :
  ```bash
  git log --oneline ORIG_HEAD..HEAD          # ce qui a changé depuis votre dernière version
  git diff ORIG_HEAD HEAD -- .env.example    # nouvelles variables à recopier dans .env
  ```
- `collectstatic` copie les CSS, JS et les dés 3D dans `staticfiles/` (ignoré par git). Indispensable en version
  hébergée (`DJANGO_DEBUG=0`) ; en local, il ne gêne pas et évite de l'oublier.
- Dés 3D : le fichier compilé `dice.bundle.js` est dans le dépôt. Node et `npm run build` ne servent que si vous
  modifiez `organizer/dice_src/`.
- La page s'affiche mal après la mise à jour ? Rechargez sans cache : `Ctrl + F5` (Windows, Linux), `Cmd + Shift + R` (macOS).

### 2. Le workflow n8n (si `n8n/workflow_game_night.json` a changé)

Pour le savoir : `git diff --stat ORIG_HEAD HEAD -- n8n/`.
1. Dans n8n, ouvrez votre ancien workflow et **désactivez-le** (interrupteur *Active*), sinon les deux se disputent
   le même chemin de webhook.
2. **Create workflow** → `⋯` → **Import from File** → `n8n/workflow_game_night.json`.
3. Reprenez l'étape 6, points 3 à 5 : même *Path* qu'avant (le site garde la même URL), puis choisissez vos
   credentials existantes (Header Auth, OpenAI, Postgres) dans chaque nœud ; pas besoin d'en recréer.
4. **Save**, testez avec **Execute workflow**, puis activez le nouveau workflow. Supprimez l'ancien quand tout marche.

### 3. La base de jeux Supabase (rare)

Seulement si un script SQL a changé : `git diff --stat ORIG_HEAD HEAD -- rag/ db/ n8n/*.sql`.
- `rag/maj_*.sql`, `n8n/etape9a_table_game_nights.sql`, `rag/create_site_reader.sql`, `db/create_site_schema.sql` :
  copiez le fichier dans Supabase → **SQL Editor** → **Run** (ces scripts peuvent être relancés).
- Nouvel export `games_export.csv.gz` partagé sur Discord : rechargez toute la base, depuis `game-night` :

  **🪟 Windows (PowerShell)**
  ```powershell
  cd rag
  .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  $env:DATABASE_URL="votre adresse de connexion postgres (étape 2)"
  python import_games.py --replace
  Remove-Item Env:DATABASE_URL
  deactivate
  cd ..
  ```
  **🐧 Linux / 🍎 macOS**
  ```bash
  cd rag
  source .venv/bin/activate
  pip install -r requirements.txt
  export DATABASE_URL="votre adresse de connexion postgres (étape 2)"
  python import_games.py --replace
  unset DATABASE_URL
  deactivate
  cd ..
  ```
  Puis relancez `rag/create_site_reader.sql` dans le SQL Editor si l'import a recréé les fonctions
  (le compte `site_reader` doit garder ses droits). Test : l'autocomplétion « pand » → « Pandemic » (étape 5).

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
| Message de jeton refusé (401 / 403) | `N8N_WEBHOOK_TOKEN` dans `.env` différent du jeton de la credential Header Auth de n8n. |
| « Impossible de joindre le workflow n8n » | Le workflow n'écoute pas : cliquez sur « Listen for test event », ou vérifiez l'URL dans `.env`. |
| n8n : « conflict with another webhook » | Un autre workflow utilise déjà ce chemin : changez le *Path* (étape 6). |

Une question ? Posez-la sur Discord, avec une capture d'écran du message d'erreur.
