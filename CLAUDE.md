# Consignes de travail sur ce dépôt

## Le site est généré, pas écrit

Les fichiers `index.html` à la racine et dans les sous-dossiers sont **produits**
par `src/build.py`. Les éditer directement est inutile : la modification
disparaît à la génération suivante.

- Un texte, un titre, un résumé Google, une URL, des données structurées →
  `src/contenu.json`
- Une structure de page, le menu, le pied de page, le fil d'Ariane, le balisage →
  `src/build.py`
- Un style que les gabarits réclament → le bloc `CSS_GABARITS` de `src/build.py`
  (il produit `css/gabarits.css`)

`css/style.css` est la feuille historique du site, écrite à la main. **Ne jamais
la faire modifier par un script.** Ce qu'il faut ajouter ou corriger passe par
`css/gabarits.css`, qui se charge après elle.

## Deux sorties, une source

`src/contenu.json` alimente deux choses :

```bash
python3 src/build.py --check         # le site statique, à la racine du dépôt
python3 src/construire_plugin.py     # l'extension WordPress, dans wordpress-plugin/
```

Après toute modification du contenu ou du générateur, **relancer les deux** :
l'extension embarque le rendu produit par `build.py`, elle se désynchronise
sinon.

## Toujours générer et contrôler avant de pousser

```bash
python3 src/build.py --check
```

Le contrôle est bloquant. Il vérifie, sur les 42 pages :

- aucune ancienne URL `/pages/…` restante, aucun lien interne mort, aucune image absente
- une balise canonique par page, aucune en double
- un seul `<h1>`, un plan de page qui ne saute pas de marche, des balises de titre appariées
- un repère `<main>`
- du JSON-LD analysable
- des titres sous 580 px et des résumés sous 985 px, mesurés comme Google les affiche
- aucune classe employée dans le contenu sans style dans `style.css` ou `gabarits.css`
- aucune consigne de rédaction visible à l'écran
- aucune page orpheline

Si le contrôle passe, pousser. S'il ne passe pas, corriger la cause dans la
source — jamais dans la page générée.

## Pousser

Le déploiement est automatique : Hostinger publie la racine du dépôt à chaque
push sur `main`.

```bash
python3 src/build.py --check
git add -A
git commit -m "description claire de la modification"
git push origin main
```

Ne pas attendre qu'on le demande : pousser dès que les modifications sont
terminées et contrôlées.

Une fois en ligne, `python3 src/tester_en_ligne.py` contrôle le site réel :
les 43 redirections, les 42 pages, les canoniques, le plan du site.

## Ajouter une page

1. Ajouter l'entrée dans `src/contenu.json` : `slug`, `parent`, `gabarit`,
   `titre`, `seo` (`title`, `description`, `canonical`), `sections`, `jsonld`.
2. Si la page remplace une ancienne URL, ajouter la ligne dans
   `src/redirections-301.csv`.
3. Si son gabarit est nouveau, ajouter son libellé court dans `LIBELLES_FIL`
   (`src/build.py`) et le répertoire racine dans `RACINES_GENEREES`.
4. Générer, contrôler, pousser.

## Ajouter une image

```bash
python3 src/optimiser_images.py     # produit le WebP quand il allège vraiment
python3 src/build.py --check        # le générateur pose alors <picture> et les dimensions
```

## Mode de travail

Travailler en autonomie : exécuter la tâche de bout en bout — modifier, générer,
contrôler, commiter, pousser — sans s'arrêter pour demander validation entre deux
étapes. En cas d'erreur, corriger avant de remonter le problème.

Deux exceptions, où il faut demander plutôt que d'inventer :

- **Aucun tarif ne s'ajoute au site.** Le site ne porte que les tarifs déjà écrits
  par l'artisan. Le prix se donne au téléphone.
- **Aucun chantier, aucun avis ne s'invente.** Les blocs « Nos dernières
  interventions » des pages de commune restent vides tant que l'artisan n'a pas
  fourni de chantiers réels — le générateur ne les publie pas et le signale à
  chaque génération.
