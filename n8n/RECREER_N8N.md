# Recréer le compte n8n (instance Jedha) à l'identique

Inventaire relevé le 14 déc. 2026 dans le compte n8n de Tom (`https://n8n.jedha.co`, n8n 2.50.9, fuseau Europe/Paris), en lecture seule.
Aucun secret n'est noté ici : les champs marqués 🔒 sont à ressaisir depuis le gestionnaire de mots de passe / Supabase / Jedha.

## Ce qu'il y a dans le compte

| Élément | Contenu |
|---|---|
| Workflows | **1 seul** : « Projet Essentials - Game-night », publié (actif) |
| Credentials | 5 (4 utilisées par le workflow, 1 inutilisée) |
| Variables | aucune (fonction payante, non disponible sur l'instance) |
| Data tables | aucune |
| Réglages du workflow | valeurs par défaut : pas d'*Error Workflow*, fuseau de l'instance (Europe/Paris), `executionOrder` v1 |
| Tags du workflow | `AI Essentials`, `RAG`, `Jedha`, `SupaBase` (facultatif) |

Le brouillon du workflow avait le 14 déc. des modifications non publiées (bouton *Publish* avec un point orange) sur 3d / 3e. Son code (prompts, SQL, JS, Python) est identique à l'export de la PR 46 : c'est **cet export qu'il faut importer** (`n8n/workflow_game_night.json` une fois la PR 46 fusionnée).

## Credentials : tous les champs à renseigner

Garder **les mêmes noms** : c'est ce nom qui apparaît dans chaque nœud de l'export, la réassociation (étape 5 de la checklist) est alors immédiate.

### 1. `OpenAI account 52` (type *OpenAI*)

| Champ | Valeur |
|---|---|
| API Key | 🔒 clé fournie par Jedha |
| Organization ID (optional) | vide |
| Base URL | `https://litellm.jedha.co` (sans `/v1`) |
| Add Custom Header | désactivé |
| Allowed HTTP Request Domains | All |

Utilisée par : 2a. IA : profil depuis le texte, 3b. Embedding des envies, 5a. IA : notes en tags, 8a. IA : explications.
Modèles (déjà dans l'export) : `openai/gpt-4o-mini`, `openai/text-embedding-3-small` (3b appelle `https://litellm.jedha.co/v1/embeddings`).

### 2. `Postgres account as postrgres` (type *Postgres*, faute de frappe d'origine : à garder pour l'import)

| Champ | Valeur |
|---|---|
| Host | `aws-1-eu-central-1.pooler.supabase.com` |
| Database | `postgres` |
| User | `postgres.zmqsnbetwdlprevhrzxe` |
| Password | 🔒 mot de passe de la base Supabase |
| Maximum Number of Connections | 100 |
| Ignore SSL Issues (Insecure) | désactivé |
| SSL | Disable |
| Port | 5432 |
| SSH Tunnel | désactivé |

Utilisée par : 3c. Recherche des jeux, 4b. Détails des jeux, 7a. Descriptions des jeux retenus, 9a. Enregistrement de la soirée (écriture dans `game_nights`).

### 3. `Postgres account as site_reader` (type *Postgres*)

Mêmes champs que la précédente, sauf :

| Champ | Valeur |
|---|---|
| User | `site_reader.zmqsnbetwdlprevhrzxe` |
| Password | 🔒 mot de passe du rôle `site_reader` (`rag/create_site_reader.sql`) |

Utilisée par : 1b. Lecture du vocabulaire.

### 4. `Header Auth account 22` (type *Header Auth*)

| Champ | Valeur |
|---|---|
| Name | `X-Webhook-Token` |
| Value | 🔒 le même jeton que `N8N_WEBHOOK_TOKEN` dans le `.env` du site |
| Allowed HTTP Request Domains | All |

Utilisée par : 1a. Réception de la soirée.

### 5. `Supabase account 33` (type *Supabase API*) : facultative

Pointe vers un **autre** projet Supabase (`https://dsknyxvgnzjsajjbeavx.supabase.co`, créé le 28 nov.) ; aucun nœud du workflow ne l'utilise. À ne recréer que si l'on en a besoin ailleurs (champs : Host, Secret Key 🔒, Allowed HTTP Request Domains = All).

## Checklist de recréation, dans l'ordre

1. Avant la suppression, si le compte existe encore : `⋯` → **Download** du workflow (sauvegarde), et vérifier que les secrets 🔒 sont bien rangés ailleurs (n8n ne les rend pas).
2. Se connecter au nouveau compte sur `https://n8n.jedha.co`.
3. **Credentials** (onglet *Credentials* → *Create credential*) : créer les 4 credentials ci-dessus avec **les mêmes noms**, puis cliquer sur *Save* ; pour OpenAI et les deux Postgres, vérifier « Connection tested successfully ».
4. **Import** : *Create workflow* → `⋯` → **Import from File** → `n8n/workflow_game_night.json` (version de la PR 46). Renommer en « Projet Essentials - Game-night » si besoin ; tags facultatifs.
5. **Réassociation** : ouvrir chacun des 10 nœuds à credential (liste ci-dessus) et vérifier que la bonne credential est sélectionnée (sinon la choisir dans la liste). Un nœud sans credential affiche un triangle rouge.
6. **Webhook** : nœud « 1a. Réception de la soirée » : Method `POST`, Path `game-night`, Authentication `Header Auth`, Respond `Using 'Respond to Webhook' Node`. Si le path `game-night` est refusé (déjà pris par l'ancien compte s'il existe encore), prendre `game-night-2` et l'utiliser à l'étape 9.
7. **Save**, puis test : **Execute workflow** avec les données de test (`n8n/donnees_test_webhook.json`), chaque nœud doit passer au vert.
8. **Publish** (activer) le workflow.
9. **Site** : dans `.env` (et sur l'hébergement s'il est déployé), `N8N_WEBHOOK_URL=https://n8n.jedha.co/webhook/game-night` (Production URL, ou le nouveau path) et `N8N_WEBHOOK_TOKEN=` le jeton de l'étape 3. Relancer le site et envoyer un scénario de démo.

Rien à refaire côté Supabase : la base, les rôles `site_reader` et la table `game_nights` sont indépendants du compte n8n.
