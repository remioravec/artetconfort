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

## Pourquoi un site statique, et pas WordPress

`docs/migration-wordpress-LISEZ-MOI.md` décrivait un passage sous WordPress :
sous-domaine, installation, thème enfant, extension SEO, extension de
redirections, mot de passe d'application, puis un script poussant les 42 pages
par l'API REST.

Ce chemin n'a pas été pris, pour trois raisons :

- **Le site est déjà statique et déjà déployé** par `git push`. Les 42 pages, leur
  balisage et leurs données structurées sont produits ici sans dépendre d'un
  hébergement PHP, d'une base de données ni d'extensions à maintenir.
- **Il n'apporte rien au référencement.** Ce qui manquait au site — les pages de
  commune, les canoniques, le fil d'Ariane balisé, les 43 redirections, le
  maillage interne — est livré, mesuré, et contrôlé automatiquement.
- **Il coûte plus cher à faire vivre.** Un WordPress, c'est des mises à jour, des
  extensions, une surface d'attaque et une page dix fois plus lourde, pour un
  artisan qui publie quelques pages par mois.

Tout reste ouvert : `src/contenu.json` est le format d'entrée de
`docs/push_wordpress.py`. Le jour où WordPress devient utile — un vrai blog tenu
par l'artisan lui-même, par exemple — la migration part de ce même fichier.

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
