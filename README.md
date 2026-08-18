# art-et-confort.com

Le site d'Art et Confort, plombier chauffagiste à Auchy-les-Mines. Site statique,
généré depuis une source unique, hébergé chez Hostinger.

**42 pages** — 1 accueil, 4 hubs de service, 19 prestations, 12 communes, 6 pages
d'information — aux URLs propres (`/entretien/contrat-entretien-chaudiere/`).

---

## Ce qu'il faut savoir en deux minutes

Le site **ne s'écrit pas à la main**. Les fichiers HTML à la racine du dépôt
(`installation/`, `entretien/`, `zone-intervention/`…) sont **produits** par
`src/build.py` à partir de `src/contenu.json`.

> Modifier une page directement dans son `index.html`, c'est perdre la
> modification à la prochaine génération. Le texte se corrige dans
> `src/contenu.json`, la mise en forme dans `src/build.py`.

```bash
python3 src/build.py --check     # génère les 42 pages et contrôle le résultat
```

Le contrôle refuse de passer si une page perd sa balise canonique, si un lien
interne pointe dans le vide, si un titre dépasse la largeur affichable par
Google, si le plan de la page saute une marche, ou si une classe employée dans
le contenu n'a de style nulle part.

---

## Le dépôt

| Chemin | Rôle |
|---|---|
| `src/contenu.json` | **La source.** Les 42 pages : titre, résumé Google, URL, page parente, gabarit, données structurées, corps découpé en sections |
| `src/build.py` | Le générateur. Pages, fil d'Ariane, données structurées, `.htaccess`, `sitemap.xml`, `robots.txt`, `404.html`, `css/gabarits.css` |
| `src/redirections-301.csv` | Les 43 redirections de l'ancienne structure `/pages/x.html` vers les nouvelles URLs |
| `src/optimiser_images.py` | WebP et logo à sa taille d'affichage. À relancer quand une image est ajoutée |
| `src/tester_en_ligne.py` | Contrôle du site **réel**, après mise en ligne |
| `css/style.css` | La feuille historique du site. **Écrite à la main, jamais touchée par le générateur** |
| `css/gabarits.css` | Généré. L'habillage que les gabarits livrés à l'audit réclamaient et qui n'existait pas |
| `js/main.js` | Menu mobile, accordéons, formulaire de contact |
| `js/mesure.js` | Comptage des demandes de devis. **Un identifiant à renseigner, ligne 28** |
| `contact.php` | Traitement du formulaire, côté serveur |
| `docs/` | Les livrables de l'audit du 15/08/2026, et l'ancien site archivé |

---

## Mise en ligne

Le déploiement se fait **par `git push`** : Hostinger reçoit un signal et publie
la racine du dépôt dans `public_html`.

```bash
python3 src/build.py --check
git add -A
git commit -m "description claire de la modification"
git push origin main
```

Puis, une fois le site en ligne :

```bash
python3 src/tester_en_ligne.py
```

87 contrôles : les 43 redirections en 301 vers la bonne URL, les 42 pages en 200
avec la bonne canonique, le plan du site et le fichier robots. Il sort en erreur
si l'un d'eux tombe — utilisable tel quel dans un contrôle automatique.

### Après la première bascule

1. Renvoyer `https://art-et-confort.com/sitemap.xml` dans la Search Console.
2. Surveiller le rapport « Pages » pendant trois semaines : les anciennes URLs
   doivent passer en « Page avec redirection », les nouvelles en « Indexée ».
3. Renseigner l'identifiant de mesure dans `js/mesure.js` (voir plus bas).

---

## L'extension WordPress

Le domaine porte aujourd'hui un **WordPress vide** : l'ancien site statique a été
remplacé par une installation neuve, et le site n'est plus en ligne. Pour le
remettre debout sans accès au serveur, tout le site est livré sous forme
d'**extension WordPress**, installable depuis wp-admin.

```bash
python3 src/construire_plugin.py
# → wordpress-plugin/art-et-confort/      l'extension, fichier par fichier
# → wordpress-plugin/art-et-confort.zip   le paquet à téléverser
```

### Installation

1. **Extensions → Ajouter → Téléverser une extension** → `art-et-confort.zip`
2. **Installer**, puis **Activer**. Les 42 pages sont créées à l'activation.
3. **Réglages → Permaliens** : vérifier « Titre de la publication », **Enregistrer**.
4. Ouvrir le site.

### Ce qu'elle pose

| | |
|---|---|
| Les 42 pages | avec leur hiérarchie réelle : `/entretien/contrat-entretien-chaudiere/` |
| Le balisage | titre et résumé Google page par page, balise canonique, aperçu réseaux |
| Les données structurées | l'entreprise et sa note 5/5 sur 47 avis, le fil d'Ariane, la prestation, les questions fréquentes |
| La charte | `style.css` et `gabarits.css`, l'en-tête, le pied de page, le menu |
| Les redirections | les 43 anciennes URLs `/pages/x.html`, en 301 |
| Le plan du site | à `/sitemap.xml`, l'adresse déjà déclarée dans la Search Console |
| Le comptage | appels, clics devis, formulaires envoyés, par gabarit de page |

Elle règle aussi les permaliens, la page d'accueil, le nom du site, et met à la
corbeille la « Page d'exemple » que WordPress crée à l'installation.

### Ce qu'elle ne fait pas

**Désactiver ou supprimer l'extension n'efface pas les pages.** Elles restent en
base avec leur contenu ; seuls l'habillage et le balisage s'arrêtent. C'est
délibéré : un script de désinstallation qui efface le site est le meilleur moyen
de le perdre sur une fausse manœuvre.

### Ce qui a été vérifié

L'extension a été installée et activée sur un WordPress 7.0.4 avec le thème
Twenty Twenty-Five — la configuration exacte de la production :

| | |
|---|---|
| Pages créées | 42, hiérarchie et URLs conformes |
| Redirections | 43/43 en 301 vers la bonne URL |
| Pages en 200 | 42/42, balise canonique conforme |
| Plan du site | 42 URLs, servi directement à `/sitemap.xml` |
| `<head>` | un seul titre, une seule canonique, un seul résumé, un seul bloc de données structurées |
| Rendu | identique au site statique, au pixel |
| Lighthouse | référencement 100, accessibilité 100, bonnes pratiques 96 |

---

## Deux façons de mettre ce site en ligne

Le même `src/contenu.json` alimente deux sorties, toutes deux construites et
contrôlées ici. Ce n'est pas une hésitation : ce sont deux hébergements
différents pour le même site.

### L'extension WordPress — la voie ouverte aujourd'hui

C'est celle qui répond à la situation : `art-et-confort.com` porte un WordPress
neuf et vide, et personne n'a besoin d'un accès au serveur pour la poser. Un
téléversement dans wp-admin, une activation, et les 42 pages sont en ligne avec
leur balisage. Le client peut ensuite modifier ses textes dans l'éditeur
WordPress qu'il connaît.

### Le site statique — plus rapide, moins d'entretien

`src/build.py` produit le site complet en HTML à la racine du dépôt. Il se
déploie par `git push` vers Hostinger, ne demande ni base de données ni
extensions à tenir à jour, et gagne quelques points de performance sur chaque
page. C'est la meilleure sortie sur le fond ; elle suppose de pouvoir écrire
dans `public_html`, ce que WordPress occupe désormais.

### Comment choisir

| | extension WordPress | site statique |
|---|---|---|
| Mise en ligne | téléversement dans wp-admin | `git push` |
| Accès serveur nécessaire | non | oui |
| Le client modifie ses textes | dans l'éditeur WordPress | dans `src/contenu.json` |
| À entretenir | cœur, thème, extensions | rien |
| Performance mesurée | 83 | 88 |
| Référencement mesuré | 100 | 100 |

Les deux sortent de la même source et rendent la même page, au pixel. Passer de
l'une à l'autre ne demande pas de réécrire le contenu.

---

## La mesure des demandes de devis

`js/mesure.js` compte les trois gestes qui rapportent :

| Évènement | Ce qu'il compte |
|---|---|
| `appel_telephone` | Un clic sur le numéro, avec l'endroit (en-tête, pied, barre mobile, contenu) |
| `clic_devis` | Un clic sur un bouton « Devis gratuit » |
| `demande_devis_confirmee` | Un formulaire réellement parti |

Chaque évènement part avec le **gabarit** de la page d'où il vient (`accueil`,
`hub`, `prestation`, `commune`, `support`). C'est ce qui permet de dire « les 12
pages de commune ont produit 9 appels ce mois-ci », et donc de décider quoi
produire ensuite.

**Pour activer :** remplacer la ligne 28 de `js/mesure.js` par l'identifiant GA4
(`G-…`) ou Tag Manager (`GTM-…`). Tant qu'elle est vide, le fichier ne charge
rien, n'envoie rien et ne pose aucun cookie — il compte quand même dans
`window.dataLayer`, ce qui permet de vérifier le montage avant d'ouvrir le
compte.

---

## Ce qui est mesuré aujourd'hui

Relevé sur un exemplaire de chaque gabarit, en conditions mobile :

| | accueil | hub | prestation | commune |
|---|---|---|---|---|
| Référencement | 100 | 100 | 100 | 100 |
| Accessibilité | 100 | 100 | 100 | 100 |
| Bonnes pratiques | 96 | 96 | 96 | 96 |
| Performance | 89 | 88 | 88 | 88 |

Balises titre : **42/42** sous les 580 px affichés par Google.
Résumés : **42/42** sous les 985 px.
Décalage de mise en page (CLS) : **0** sur les quatre gabarits.

---

## Ce qui attend l'artisan

Deux choses, et le générateur les signale à chaque génération :

- **Les chantiers par commune.** Les 12 pages de commune portaient un bloc « Nos
  dernières interventions » vide, avec une consigne de rédaction qui s'affichait
  telle quelle à l'écran. Le bloc n'est pas publié tant qu'il est vide. Trois
  chantiers réels et une photo par commune : c'est ce qui rend ces pages
  différentes les unes des autres, et ce qui leur évite d'être désindexées.
- **La grille tarifaire.** Aucun tarif n'est affiché : le site ne porte que ce que
  l'artisan a déjà écrit. Le tarif se donne au téléphone.
