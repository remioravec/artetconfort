# Passage en WordPress — art-et-confort.com

## Ce que contient ce dossier

| Fichier | Rôle |
|---|---|
| `contenu-wordpress.json` | Les **42 pages**, avec titre, slug, page parente, gabarit, titre et résumé Google, données structurées, et le corps découpé en sections |
| `push_wordpress.py` | Pousse les 42 pages dans WordPress **via l'API REST**. Idempotent : relançable sans créer de doublon |
| `theme-art-et-confort/` | Thème enfant qui reprend **le CSS réel du site actuel**, sans refonte. Porte aussi les données structurées et expose les métas SEO à l'API REST |
| `redirections-301.csv` | Les 44 redirections de l'ancienne structure `/pages/x.html` vers les nouvelles URLs |

## Pourquoi ce chemin, et pas le connecteur

- Le **connecteur Hostinger est en lecture seule** sur les fichiers : il lit, il n'écrit pas.
- Le **connecteur WordPress de Composio** ne pilote que WordPress.com / Jetpack, et uniquement des **brouillons d'articles** (`CREATE_DRAFT_POST`). Il ne crée pas de pages, pas de hiérarchie, pas de slug, pas de méta SEO. Inutilisable pour ce site.
- L'API REST native de WordPress fait tout cela. C'est elle qu'on utilise, avec un **identifiant d'application**.

## Ordre d'exécution

### 1. Installer WordPress — sur un sous-domaine, pas sur le domaine
Le site actuel reste en ligne pendant toute la construction. Depuis hPanel, ou par le connecteur Hostinger :
`hosting_createWebsiteSubdomainV1` (sous-domaine `new`) puis `hosting_installWordPressV1`.

**Ne jamais installer WordPress sur `art-et-confort.com` directement** : cela écrase le site en production.

### 2. Régler WordPress
- Réglages → Permaliens → **Titre de la publication**
- Extension SEO : Rank Math ou Yoast (le script écrit pour les deux)
- Extension de redirections (Redirection, ou Rank Math)
- Thème : déposer `theme-art-et-confort/` dans `wp-content/themes/` et l'activer
- Utilisateurs → Profil → **Mots de passe d'application** → en créer un

### 3. Pousser les pages
```bash
export WP_URL="https://new.art-et-confort.com"
export WP_USER="votre_identifiant"
export WP_APP_PASSWORD="xxxx xxxx xxxx xxxx xxxx xxxx"

python3 push_wordpress.py --dry-run     # contrôle : 42 pages, rien n'est écrit
python3 push_wordpress.py               # création réelle
```
Le script écrit `etat-wordpress.json` (slug → ID). Relancé, il **met à jour** au lieu de recréer.

### 4. Importer les redirections
`redirections-301.csv` dans l'extension de redirections. Les deux dernières lignes correspondent
aux pages fusionnées lors de l'audit du 15/08/2026.

### 5. Basculer
Une fois le sous-domaine contrôlé : bascule du domaine principal, puis renvoi du plan du site
dans Search Console.

## Contrôles avant bascule
- [ ] 42 pages en ligne, hiérarchie correcte (`/entretien/contrat-entretien-chaudiere/`)
- [ ] Titre et résumé Google repris sur les 42 pages
- [ ] Les 44 redirections répondent en 301
- [ ] Fil d'Ariane et fiche entreprise validés au test des résultats enrichis
- [ ] Aucun tarif affiché : le site ne porte que les tarifs déjà écrits par l'artisan

## Ce qui reste à décider
- Les blocs « Nos chantiers » des 12 pages de commune attendent 3 chantiers réels + photo par commune
- La grille tarifaire n'est pas publiée : le tarif se donne au téléphone
