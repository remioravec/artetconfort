#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Générateur du site art-et-confort.com.

Une seule source de vérité : src/contenu.json (les 42 pages issues de l'audit du
15/08/2026). Ce script en tire le site statique complet, aux URLs propres, avec
le balisage, les données structurées, le fil d'Ariane, le maillage interne, les
redirections et le plan du site.

    python3 src/build.py            # génère
    python3 src/build.py --check    # génère puis contrôle

Rien n'est écrit à la main dans les pages : tout se corrige ici ou dans le JSON.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "src" / "contenu.json"
REDIRECTIONS = RACINE / "src" / "redirections-301.csv"

DOMAINE = "https://art-et-confort.com"
TELEPHONE_LIEN = "tel:0688803229"
TELEPHONE_AFFICHE = "06 88 80 32 29"
DATE_MAJ = date.today().isoformat()

# Les répertoires que le générateur possède : il les efface avant de reconstruire.
# Tout le reste (css, js, images, contact.php, docs, src) lui est étranger.
RACINES_GENEREES = ["installation", "entretien", "depannage", "plomberie", "zone-intervention",
                    "contact", "artisan-chauffagiste", "avis-clients", "certifications-rge",
                    "mentions-legales"]

# Les deux pages fusionnées à l'audit : elles n'existent plus, leurs URLs pointent
# désormais sur la page qui les absorbe (voir redirections-301.csv).
FUSIONS = {
    "/pages/installateur-rge.html": "/certifications-rge/",
    "/pages/qui-sommes-nous.html": "/artisan-chauffagiste/",
}


# --------------------------------------------------------------------------- #
# Chargement et calcul des URLs
# --------------------------------------------------------------------------- #

def charger():
    donnees = json.loads(SOURCE.read_text(encoding="utf-8"))
    pages = donnees["pages"]
    par_slug = {p["slug"]: p for p in pages}

    for page in pages:
        page["url"] = url_de(page)
        page["chemin"] = chemin_de(page["url"])
    return donnees["site"], pages, par_slug


def url_de(page) -> str:
    """L'URL propre de la page. Le canonical du JSON fait foi ; à défaut on la
    déduit de la hiérarchie parent → slug."""
    canonical = (page.get("seo") or {}).get("canonical")
    if canonical:
        chemin = canonical.replace(DOMAINE, "")
        return chemin if chemin.startswith("/") else "/" + chemin
    if page["slug"] == "accueil":
        return "/"
    if page.get("parent"):
        return f"/{page['parent']}/{page['slug']}/"
    return f"/{page['slug']}/"


def chemin_de(url: str) -> Path:
    """Le fichier sur disque qui répond à cette URL."""
    return RACINE / (url.strip("/") + "/index.html" if url != "/" else "index.html")


def table_de_reecriture(pages) -> dict[str, str]:
    """ancienne URL → nouvelle URL, pour tous les liens internes du contenu."""
    table = dict(FUSIONS)
    for page in pages:
        ancienne = page.get("ancienne_url")
        if not ancienne:
            continue
        chemin_ancien = ancienne.replace(DOMAINE, "") or "/"
        table[chemin_ancien] = page["url"]
        table[DOMAINE + chemin_ancien] = DOMAINE + page["url"]
    for ancienne, nouvelle in list(FUSIONS.items()):
        table[DOMAINE + ancienne] = DOMAINE + nouvelle
    return table


def reecrire(texte: str, table: dict[str, str]) -> str:
    """Remplace toutes les anciennes URLs par les nouvelles. Les clés les plus
    longues d'abord, sinon /pages/entretien.html mangerait
    /pages/entretien-climatisation.html."""
    for ancienne in sorted(table, key=len, reverse=True):
        texte = texte.replace(ancienne, table[ancienne])
    return texte


def fil_dariane(page, par_slug) -> list[dict]:
    """La chaîne Accueil → … → page, dans l'ordre."""
    chaine, courant = [], page
    while courant is not None:
        chaine.append(courant)
        parent = courant.get("parent")
        courant = par_slug.get(parent) if parent else None
    chaine.reverse()

    fil = [{"nom": "Accueil", "url": "/"}]
    for etape in chaine:
        if etape["slug"] == "accueil":
            continue
        fil.append({"nom": nom_court(etape), "url": etape["url"]})
    return fil


# Le libellé court de chaque page dans le fil d'Ariane et dans les données
# structurées. Le titre complet porte la géographie parce qu'il sert dans les
# résultats de recherche ; le fil, lui, doit se lire d'un coup d'œil.
LIBELLES_FIL = {
    "accueil": "Accueil",
    # Les quatre silos
    "installation": "Installation",
    "entretien": "Entretien",
    "depannage": "Dépannage",
    "plomberie": "Plomberie",
    # Installation
    "pose-remplacement-chaudiere": "Chaudière",
    "installation-pompe-a-chaleur": "Pompe à chaleur",
    "installation-climatisation": "Climatisation",
    "remplacement-chauffe-eau": "Chauffe-eau",
    "installation-poeles-inserts": "Poêle et insert",
    "panneaux-solaires": "Panneaux solaires",
    # Entretien
    "contrat-entretien-chaudiere": "Contrat d'entretien de chaudière",
    "entretien-pompe-a-chaleur": "Entretien de pompe à chaleur",
    "entretien-climatisation": "Entretien de climatisation",
    "entretien-chauffe-eau-vmc": "Entretien de chauffe-eau et VMC",
    "ramonage-poeles-inserts": "Ramonage",
    # Dépannage
    "reparation-chaudiere": "Dépannage de chaudière",
    "depannage-pompe-a-chaleur": "Dépannage de pompe à chaleur",
    "reparation-climatisation": "Dépannage de climatisation",
    "depannage-poele-granules": "Dépannage de poêle à granulés",
    "depannage-chauffage-urgence": "Urgence chauffage",
    # Plomberie
    "renovation-salle-de-bain": "Rénovation de salle de bain",
    "reseaux-eau-sanitaires": "Réseaux d'eau et sanitaires",
    "plombier-lens-bethune": "Plombier et recherche de fuite",
    # Pages d'information
    "artisan-chauffagiste": "Qui sommes-nous",
    "certifications-rge": "Certifications RGE",
    "avis-clients": "Avis clients",
    "zone-intervention": "Zone d'intervention",
    "contact": "Contact",
    "mentions-legales": "Mentions légales",
}


def nom_court(page) -> str:
    """Le libellé court de la page. Table explicite pour les 30 pages fixes ;
    pour les communes, le nom de la commune suffit."""
    if page["slug"] in LIBELLES_FIL:
        return LIBELLES_FIL[page["slug"]]
    if page["gabarit"] == "commune":
        return nom_commune(page)
    titre = re.split(r"\s+[-–—]\s+", page["titre"])[0]
    titre = re.sub(r"\s+à Lens et Béthune$", "", titre)
    return titre.strip()


# --------------------------------------------------------------------------- #
# Le châssis : menu, pied de page, barre mobile
# --------------------------------------------------------------------------- #

def entete(pages, par_slug) -> str:
    """Le menu. Il porte désormais les 4 pages qui n'étaient reliées à rien
    (poêles et inserts, panneaux solaires, dépannage de poêle, ramonage) et
    l'entrée « Zone d'intervention » qui ouvre les pages de commune."""
    u = lambda slug: par_slug[slug]["url"]

    silos = [
        ("Installation", u("installation"), "Nos installations", [
            ("fa-fire", "Chaudière gaz à condensation", u("pose-remplacement-chaudiere")),
            ("fa-wind", "Pompe à chaleur air-eau et air-air", u("installation-pompe-a-chaleur")),
            ("fa-snowflake", "Climatisation réversible", u("installation-climatisation")),
            ("fa-shower", "Chauffe-eau et ballon", u("remplacement-chauffe-eau")),
            ("fa-fire-flame-curved", "Poêle à granulés et insert", u("installation-poeles-inserts")),
            ("fa-solar-panel", "Panneaux solaires", u("panneaux-solaires")),
        ]),
        ("Entretien", u("entretien"), "Nos entretiens", [
            ("fa-tools", "Contrat d'entretien de chaudière", u("contrat-entretien-chaudiere")),
            ("fa-cogs", "Entretien de pompe à chaleur", u("entretien-pompe-a-chaleur")),
            ("fa-snowflake", "Entretien de climatisation", u("entretien-climatisation")),
            ("fa-faucet-drip", "Entretien de chauffe-eau et VMC", u("entretien-chauffe-eau-vmc")),
            ("fa-broom", "Ramonage de poêle et insert", u("ramonage-poeles-inserts")),
        ]),
        ("Dépannage", u("depannage"), "Dépannage rapide", [
            ("fa-fire-burner", "Dépannage de chaudière", u("reparation-chaudiere")),
            ("fa-wrench", "Dépannage de pompe à chaleur", u("depannage-pompe-a-chaleur")),
            ("fa-screwdriver-wrench", "Dépannage de climatisation", u("reparation-climatisation")),
            ("fa-fire-flame-simple", "Dépannage de poêle à granulés", u("depannage-poele-granules")),
            ("fa-bolt", "Chauffage en panne, urgence", u("depannage-chauffage-urgence")),
        ]),
        ("Plomberie", u("plomberie"), "Plomberie sanitaire", [
            ("fa-bath", "Rénovation de salle de bain", u("renovation-salle-de-bain")),
            ("fa-faucet", "Réseaux d'eau et sanitaires", u("reseaux-eau-sanitaires")),
            ("fa-magnifying-glass", "Plombier, fuite et dépannage", u("plombier-lens-bethune")),
        ]),
    ]

    communes = sorted((p for p in pages if p["gabarit"] == "commune"),
                      key=lambda p: nom_commune(p))
    silos.append(("Zone d'intervention", u("zone-intervention"), "Nos communes", [
        ("fa-location-dot", nom_commune(p), p["url"]) for p in communes
    ]))

    blocs = []
    for libelle, lien, titre_menu, entrees in silos:
        items = "\n".join(
            f'       <li><a href="{href}"><i class="fas {icone}"></i> {texte}</a></li>'
            for icone, texte, href in entrees)
        blocs.append(f"""    <li>
     <a href="{lien}">{libelle} <i class="fas fa-chevron-down arrow"></i></a>
     <div class="mega-menu">
      <div class="mega-menu-title">{titre_menu}</div>
      <ul class="mega-menu-list">
{items}
      </ul>
     </div>
    </li>""")

    return f"""<header class="header">
 <div class="container">
  <nav class="navbar">
   <a href="/" class="logo">
    <picture><source srcset="/images/logo-entete.webp" type="image/webp"><img src="/images/logo-entete.png" alt="Art et Confort plombier chauffagiste Lens Béthune - logo" class="logo-img" width="154" height="80" fetchpriority="high" decoding="async"></picture>
   </a>

   <button class="mobile-toggle" aria-label="Menu">
    <i class="fas fa-bars"></i>
   </button>

   <ul class="nav-menu">
{chr(10).join(blocs)}
   </ul>

   <div class="header-cta">
    <a href="{TELEPHONE_LIEN}" class="header-phone">
     <i class="fas fa-phone-volume"></i>
     {TELEPHONE_AFFICHE}
    </a>
    <a href="{u('contact')}" class="btn btn-primary btn-sm">Devis gratuit</a>
   </div>
  </nav>
 </div>
</header>"""


def nom_commune(page) -> str:
    return re.sub(r"^Plombier chauffagiste à\s+", "", page["titre"]).split(" (")[0]


def pied(pages, par_slug) -> str:
    """Le pied de page. Il porte les prestations qui signent, les pages
    d'information et les 12 communes — c'est le filet qui garantit qu'aucune
    page n'est orpheline."""
    u = lambda slug: par_slug[slug]["url"]
    communes = sorted((p for p in pages if p["gabarit"] == "commune"), key=nom_commune)
    liens_communes = "\n".join(
        f'     <li><a href="{p["url"]}">{nom_commune(p)}</a></li>' for p in communes)

    services = [
        ("Installation de pompe à chaleur", u("installation-pompe-a-chaleur")),
        ("Remplacement de chaudière", u("pose-remplacement-chaudiere")),
        ("Installation de climatisation", u("installation-climatisation")),
        ("Remplacement de chauffe-eau", u("remplacement-chauffe-eau")),
        ("Poêle à granulés et insert", u("installation-poeles-inserts")),
        ("Panneaux solaires", u("panneaux-solaires")),
        ("Contrat d'entretien de chaudière", u("contrat-entretien-chaudiere")),
        ("Ramonage de poêle et insert", u("ramonage-poeles-inserts")),
        ("Rénovation de salle de bain", u("renovation-salle-de-bain")),
        ("Dépannage en urgence", u("depannage-chauffage-urgence")),
    ]
    infos = [
        ("Qui sommes-nous", u("artisan-chauffagiste")),
        ("Nos certifications RGE", u("certifications-rge")),
        ("Zone d'intervention", u("zone-intervention")),
        ("Avis clients", u("avis-clients")),
        ("Contact et devis gratuit", u("contact")),
        ("Mentions légales", u("mentions-legales")),
    ]
    ligne = lambda paires: "\n".join(f'     <li><a href="{h}">{t}</a></li>' for t, h in paires)

    return f"""<footer class="footer">
 <div class="container">
  <div class="footer-grid">
   <div>
    <a href="/" class="logo" style="margin-bottom:1rem;">
     <picture><source srcset="/images/logo-pied.webp" type="image/webp"><img src="/images/logo-pied.png" alt="Art et Confort - Plombier Chauffagiste" class="logo-img logo-img--footer" width="154" height="80" loading="lazy" decoding="async"></picture>
    </a>
    <p>Votre artisan plombier chauffagiste certifié RGE à Lens et Béthune. Plus de 15 ans d'expérience au service de votre confort.</p>
    <div class="certif-badges" style="margin-top:1rem;">
     <span class="certif-badge" style="background:rgba(255,255,255,0.1);border-color:rgba(255,255,255,0.2);color:white;"><i class="fas fa-check" style="color:#27ae60;"></i> RGE</span>
    </div>
   </div>
   <div>
    <h3>Nos prestations</h3>
    <ul class="footer-links">
{ligne(services)}
    </ul>
   </div>
   <div>
    <h3>Informations</h3>
    <ul class="footer-links">
{ligne(infos)}
    </ul>
   </div>
   <div>
    <h3>Contact</h3>
    <div class="footer-contact-item">
     <i class="fas fa-map-marker-alt"></i>
     <span>28 Rue Casimir Beugnet<br>62138 Auchy-les-Mines</span>
    </div>
    <div class="footer-contact-item">
     <i class="fas fa-phone"></i>
     <a href="{TELEPHONE_LIEN}">{TELEPHONE_AFFICHE}</a>
    </div>
    <div class="footer-contact-item">
     <i class="fas fa-envelope"></i>
     <a href="mailto:watrelot.francois@free.fr">watrelot.francois@free.fr</a>
    </div>
    <div class="footer-contact-item">
     <i class="fas fa-clock"></i>
     <span>Lun-Ven : 8h-18h<br>Sam : sur RDV</span>
    </div>
   </div>
  </div>
  <div class="footer-communes">
   <h3>Plombier chauffagiste dans votre commune</h3>
   <ul class="footer-communes-list">
{liens_communes}
   </ul>
  </div>
  <div class="footer-bottom">
   <p>&copy; {date.today().year} Art et Confort - François Watrelot. Tous droits réservés. | <a href="{u('mentions-legales')}">Mentions légales</a> | <a href="/sitemap.xml">Plan du site</a> | Page mise à jour le <time datetime="{DATE_MAJ}">{DATE_MAJ}</time></p>
  </div>
 </div>
</footer>

<div class="mobile-phone-sticky">
 <a href="{TELEPHONE_LIEN}" class="sticky-phone"><i class="fas fa-phone"></i> Appeler</a>
 <a href="{u('contact')}" class="sticky-devis"><i class="fas fa-file-lines"></i> Devis gratuit</a>
</div>"""


def fil_visible(fil) -> str:
    """Le fil d'Ariane affiché. Sur l'accueil, il n'y a rien à afficher."""
    if len(fil) < 2:
        return ""
    elements = []
    for i, etape in enumerate(fil):
        dernier = i == len(fil) - 1
        if dernier:
            elements.append(f'<li aria-current="page">{echapper(etape["nom"])}</li>')
        else:
            elements.append(f'<li><a href="{etape["url"]}">{echapper(etape["nom"])}</a></li>')
    return f"""<nav class="fil-ariane" aria-label="Fil d'Ariane">
 <div class="container">
  <ol>
   {chr(10)   .join(elements)}
  </ol>
 </div>
</nav>"""


def echapper(texte: str) -> str:
    return (texte.replace("&", "&amp;").replace("<", "&lt;")
                 .replace(">", "&gt;").replace('"', "&quot;"))


# --------------------------------------------------------------------------- #
# Données structurées
# --------------------------------------------------------------------------- #

def entite_plumber(site) -> dict:
    return {
        "@type": "Plumber",
        "@id": DOMAINE + "/#entreprise",
        "name": site["nom"],
        "url": DOMAINE + "/",
        "image": DOMAINE + "/images/logo.png",
        "telephone": site["identite"]["telephone"],
        "email": site["identite"]["email"],
        "priceRange": "€€",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "28 Rue Casimir Beugnet",
            "addressLocality": "Auchy-les-Mines",
            "postalCode": "62138",
            "addressRegion": "Hauts-de-France",
            "addressCountry": "FR",
        },
        "geo": {"@type": "GeoCoordinates", "latitude": 50.5083, "longitude": 2.7833},
        "openingHoursSpecification": [{
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "opens": "08:00", "closes": "18:00",
        }],
        "aggregateRating": {
            "@type": "AggregateRating", "ratingValue": "5",
            "bestRating": "5", "worstRating": "1", "ratingCount": "47", "reviewCount": "47",
        },
    }


def donnees_structurees(page, site, fil, table) -> str:
    """Un seul bloc JSON-LD par page, sous forme de @graph.

    Il contient toujours : l'entreprise (avec sa note 5/5 sur 47 avis, y compris
    sur les pages de prestation — c'était un ticket de la roadmap), le fil
    d'Ariane balisé, et la page elle-même. S'y ajoute ce que le contenu apporte :
    FAQPage, Service, etc.
    """
    entreprise = entite_plumber(site)
    # Le contenu apporte parfois davantage sur l'entreprise que la fiche de base :
    # les avis rédigés un par un, le catalogue de prestations. On les reprend,
    # sans laisser le JSON écraser les champs déjà posés (URLs, @id, adresse).
    for bloc in aplatir(page.get("jsonld")):
        if bloc.get("@type") in ("Plumber", "LocalBusiness"):
            for cle, valeur in bloc.items():
                if cle not in ("@context", "@type", "@id") and cle not in entreprise:
                    entreprise[cle] = valeur

    graphe = [entreprise]

    graphe.append({
        "@type": "BreadcrumbList",
        "@id": DOMAINE + page["url"] + "#ariane",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": etape["nom"],
             "item": DOMAINE + etape["url"]}
            for i, etape in enumerate(fil)
        ],
    })

    graphe.append({
        "@type": "WebPage",
        "@id": DOMAINE + page["url"] + "#page",
        "url": DOMAINE + page["url"],
        "name": page["seo"]["title"],
        "description": page["seo"]["description"],
        "inLanguage": "fr-FR",
        "dateModified": DATE_MAJ,
        "isPartOf": {"@id": DOMAINE + "/#site"},
        "about": {"@id": DOMAINE + "/#entreprise"},
        "breadcrumb": {"@id": DOMAINE + page["url"] + "#ariane"},
    })

    graphe.append({
        "@type": "WebSite",
        "@id": DOMAINE + "/#site",
        "url": DOMAINE + "/",
        "name": site["nom"],
        "inLanguage": "fr-FR",
        "publisher": {"@id": DOMAINE + "/#entreprise"},
    })

    a_deja_un_service = False
    for bloc in aplatir(page.get("jsonld")):
        type_ = bloc.get("@type")
        # L'entreprise, le fil d'Ariane et le site sont déjà posés ci-dessus,
        # avec les bonnes URLs. On ne garde du JSON que ce qu'il apporte en plus.
        if type_ in (None, "Plumber", "LocalBusiness", "BreadcrumbList", "WebPage", "WebSite"):
            continue
        if type_ == "Service":
            # Le contenu porte déjà sa fiche de prestation : on la rattache à
            # l'entreprise plutôt que d'en poser une seconde.
            a_deja_un_service = True
            bloc.setdefault("@id", DOMAINE + page["url"] + "#prestation")
            bloc["provider"] = {"@id": DOMAINE + "/#entreprise"}
        bloc.pop("@context", None)
        graphe.append(bloc)

    if page["gabarit"] in ("prestation", "hub") and not a_deja_un_service:
        graphe.append({
            "@type": "Service",
            "@id": DOMAINE + page["url"] + "#prestation",
            "name": nom_court(page),
            "description": page["seo"]["description"],
            "serviceType": nom_court(page),
            "provider": {"@id": DOMAINE + "/#entreprise"},
            "areaServed": [{"@type": "City", "name": v} for v in
                           ("Lens", "Béthune", "Liévin", "Hénin-Beaumont", "Carvin", "Arras")],
        })

    charge = {"@context": "https://schema.org", "@graph": graphe}
    texte = json.dumps(charge, ensure_ascii=False, indent=1)
    texte = reecrire(texte, table)
    return f'<script type="application/ld+json">\n{texte}\n</script>'


def aplatir(jsonld):
    """Le JSON range parfois les blocs dans un @graph, parfois à plat. On
    ramène tout à une liste de dictionnaires."""
    if not jsonld:
        return []
    blocs = jsonld if isinstance(jsonld, list) else [jsonld]
    sortie = []
    for bloc in blocs:
        if not isinstance(bloc, dict):
            continue
        if "@graph" in bloc:
            sortie.extend(b for b in bloc["@graph"] if isinstance(b, dict))
        else:
            sortie.append(bloc)
    return sortie


# --------------------------------------------------------------------------- #
# Le corps de la page
# --------------------------------------------------------------------------- #

# Une consigne à l'artisan, échappée dans le JSON, s'afficherait telle quelle
# aux visiteurs et à Google. On la retient ici : la section qui n'a rien d'autre
# à dire ne part pas en ligne, et la consigne reste dans le dépôt (voir le
# récapitulatif imprimé en fin de génération).
PLACEHOLDER = re.compile(r"&lt;!--.*?--&gt;", re.S)

# Les gabarits de commune écrivent « Voir tout le installation ». On répare :
# le lien vers le silo est un lien qui compte, il doit se lire.
LIENS_SILO = {
    "installation": "Voir toutes nos installations",
    "entretien": "Voir tous nos entretiens",
    "dépannage": "Voir tous nos dépannages",
    "depannage": "Voir tous nos dépannages",
    "plomberie": "Voir toutes nos prestations de plomberie",
}

sections_retirees: list[tuple[str, str]] = []


APPEL_BANDEAU = f"""
<div class="hero-cta">
<a class="btn btn-orange" href="{TELEPHONE_LIEN}"><i class="fas fa-phone"></i> {TELEPHONE_AFFICHE}</a>
<a class="btn btn-outline-white" href="%%CONTACT%%"><i class="fas fa-file-lines"></i> Demander un devis</a>
</div>
"""


def appel_dans_le_bandeau(html: str, url_contact: str) -> str:
    """Toute page doit proposer d'appeler sans avoir à faire défiler.

    Cinq pages arrivaient avec un bandeau nu — un titre, une phrase, rien
    d'autre. Sur mobile, le premier bouton se trouvait entre 4 300 et 6 500 px
    plus bas. La pire était « Dépannage chauffage en urgence » : une page
    d'urgence sans numéro à portée de pouce.

    Le bandeau relève du gabarit, pas du texte : la règle vaut pour toutes les
    pages, y compris celles qui seront écrites demain.
    """
    if "btn" in html or "hero" not in html:
        return html
    appel = APPEL_BANDEAU.replace("%%CONTACT%%", url_contact)
    return re.sub(r"(\s*</div>\s*</section>\s*)$", appel + r"\1", html, count=1)


def corps(page, table, url_contact="/contact/") -> str:
    morceaux = []
    for indice, section in enumerate(page["sections"]):
        html = section["html"]
        if indice == 0:
            html = appel_dans_le_bandeau(html, url_contact)

        consignes = PLACEHOLDER.findall(html)
        if consignes:
            sans_consigne = PLACEHOLDER.sub("", html)
            if not texte_visible(sans_consigne):
                # La section ne contient que la consigne : rien à publier.
                sections_retirees.append((page["url"], section.get("titre") or section["classe"]))
                continue
            html = sans_consigne

        html = reecrire(html, table)
        html = corriger_liens_silo(html)
        html = alleger_images(html)
        html = chiffres_hors_titres(html)
        morceaux.append(html)
    return corriger_niveaux_titres("\n\n".join(morceaux))


def chiffres_hors_titres(html: str) -> str:
    """« 7 km », « 5/5 », « 15+ » sont des chiffres, pas des titres. Écrits en
    <h3> juste sous le <h1>, ils cassaient le plan de la page pour un lecteur
    d'écran comme pour Google. Ils deviennent du texte, à l'identique à l'œil."""
    return re.sub(r'(<div class="stat-item"[^>]*>\s*)<h3>(.*?)</h3>',
                  r'\1<p class="stat-value">\2</p>', html, flags=re.S)


def corriger_niveaux_titres(html: str) -> str:
    """Le plan de la page doit descendre marche par marche : après un h2 vient
    un h3, jamais un h4. On ne remonte jamais un titre au-dessus de son rang
    d'origine — on comble seulement les marches sautées, et la balise fermante
    suit le niveau réellement écrit par son ouvrante."""
    # Chaque entrée retient le niveau d'origine et celui réellement écrit. Deux
    # titres de même rang d'origine ressortent donc au même rang : les quatre
    # atouts d'une page restent quatre frères, ils ne s'emboîtent pas.
    hierarchie: list[tuple[int, int]] = []
    ouvertes: list[int] = []

    def traiter(m):
        ferme, niveau, attributs = m.group(1), int(m.group(2)), m.group(3)

        if ferme:
            return f"</h{ouvertes.pop() if ouvertes else niveau}>"

        while hierarchie and hierarchie[-1][0] >= niveau:
            hierarchie.pop()
        corrige = min(6, hierarchie[-1][1] + 1) if hierarchie else 1
        hierarchie.append((niveau, corrige))
        ouvertes.append(corrige)
        return f"<h{corrige}{attributs}>"

    return re.sub(r"<(/?)h([1-6])([^>]*)>", traiter, html)


def texte_visible(html: str) -> str:
    """Ce que la section dit encore, une fois son titre mis de côté. Une section
    réduite à « Nos chantiers · Nos dernières interventions à Wingles » n'a rien
    à publier : c'est un cadre vide."""
    sans_titres = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", " ", html, flags=re.S)
    sans_titres = re.sub(r'<span class="subtitle">.*?</span>', " ", sans_titres, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sans_titres)).strip()


def corriger_liens_silo(html: str) -> str:
    def traiter(m):
        return LIENS_SILO.get(m.group(1).lower(), m.group(0))
    return re.sub(r"Voir tout le ([A-Za-zéèêàâîôûç]+)", traiter, html)


def alleger_images(html: str) -> str:
    """Ticket « alléger les images des pages de prestation ».

    Trois gestes : le chargement différé, le WebP quand il fait gagner du poids,
    et les dimensions de l'image pour que la page ne saute pas pendant qu'elle
    charge. Le fichier d'origine reste toujours servi en second : un navigateur
    qui ne lit pas le WebP affiche la photo quand même.
    """
    def traiter_img(m):
        balise = m.group(0)
        if "loading=" not in balise:
            balise = balise.replace("<img", '<img loading="lazy"', 1)
        if "decoding=" not in balise:
            balise = balise.replace("<img", '<img decoding="async"', 1)

        source = re.search(r'src="(/images/[^"]+)"', balise)
        if not source:
            return balise

        if "width=" not in balise:
            taille = dimensions(source.group(1))
            if taille:
                balise = balise.replace(
                    "<img", f'<img width="{taille[0]}" height="{taille[1]}"', 1)

        webp = version_webp(source.group(1))
        if not webp:
            return balise
        return f'<picture><source srcset="{webp}" type="image/webp">{balise}</picture>'

    def traiter_fond(m):
        chemin = m.group(1)
        webp = version_webp(chemin)
        if not webp:
            return m.group(0)
        # La première déclaration sert de secours : un navigateur qui ne
        # comprend pas image-set() la garde et affiche le JPEG.
        return (f"background-image: url('{chemin}'); "
                f"background-image: image-set(url('{webp}') type('image/webp'), "
                f"url('{chemin}') type('image/jpeg'))")

    html = re.sub(r"<img\b[^>]*>", traiter_img, html)
    html = re.sub(r"background-image:\s*url\('(/images/[^']+)'\)", traiter_fond, html)
    return html


def version_webp(chemin: str) -> str | None:
    """Le WebP de cette image, s'il existe. src/optimiser_images.py n'en produit
    que lorsqu'il allège réellement le fichier."""
    candidat = re.sub(r"\.(jpe?g|png)$", ".webp", chemin, flags=re.I)
    if candidat == chemin:
        return None
    return candidat if (RACINE / candidat.lstrip("/")).exists() else None


_dimensions: dict[str, tuple[int, int] | None] = {}


def dimensions(chemin: str) -> tuple[int, int] | None:
    """Largeur et hauteur du fichier, lues une seule fois."""
    if chemin in _dimensions:
        return _dimensions[chemin]
    taille = None
    fichier = RACINE / chemin.lstrip("/")
    if fichier.exists():
        try:
            from PIL import Image
            with Image.open(fichier) as image:
                taille = image.size
        except Exception:
            taille = None
    _dimensions[chemin] = taille
    return taille


def image_sociale(page) -> str:
    """La première image de la page, pour l'aperçu sur les réseaux."""
    for section in page["sections"]:
        trouve = re.search(r"/images/[A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp)", section["html"])
        if trouve:
            return DOMAINE + trouve.group(0)
    return DOMAINE + "/images/logo.png"


def rendre(page, site, pages, par_slug, table, entete_html, pied_html) -> str:
    seo = page["seo"]
    url_absolue = DOMAINE + page["url"]
    fil = fil_dariane(page, par_slug)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{echapper(seo['title'])}</title>
<meta name="description" content="{echapper(seo['description'])}">
<link rel="canonical" href="{url_absolue}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="author" content="Art et Confort - François Watrelot">
<meta name="geo.region" content="FR-62">
<meta name="geo.placename" content="Auchy-les-Mines">

<meta property="og:type" content="website">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="Art et Confort">
<meta property="og:title" content="{echapper(seo['title'])}">
<meta property="og:description" content="{echapper(seo['description'])}">
<meta property="og:url" content="{url_absolue}">
<meta property="og:image" content="{image_sociale(page)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{echapper(seo['title'])}">
<meta name="twitter:description" content="{echapper(seo['description'])}">
<meta name="twitter:image" content="{image_sociale(page)}">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" media="print" onload="this.media='all';this.onload=null">
<noscript><link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css"></noscript>
<link rel="icon" href="/images/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/images/favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="/images/favicon-16.png">
<link rel="apple-touch-icon" sizes="180x180" href="/images/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#0490ac">
<link rel="stylesheet" href="/css/style.css">
<link rel="stylesheet" href="/css/gabarits.css">

{donnees_structurees(page, site, fil, table)}
</head>
<body data-gabarit="{page['gabarit']}">

{entete_html}

{fil_visible(fil)}

<main id="contenu">
{corps(page, table, par_slug['contact']['url'])}
</main>

{pied_html}

<script src="/js/main.js"></script>
<script src="/js/mesure.js" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Fichiers annexes : .htaccess, sitemap
# --------------------------------------------------------------------------- #

def redirections() -> list[tuple[str, str]]:
    """Les couples (ancienne URL, nouvelle URL) de src/redirections-301.csv."""
    couples = []
    for ligne in REDIRECTIONS.read_text(encoding="utf-8").splitlines()[1:]:
        if not ligne.strip():
            continue
        source, cible, _ = ligne.split(";")
        couples.append((source, cible))
    return couples


def ecrire_htaccess(pages):
    # Tout passe par mod_rewrite, y compris les 301. Mélanger « Redirect » de
    # mod_alias et « RewriteRule » de mod_rewrite dans un même .htaccess donne
    # un ordre d'exécution qui dépend d'Apache, pas du fichier : une seule
    # mécanique, et l'ordre écrit est l'ordre appliqué.
    lignes = [f"RewriteRule ^{re.escape(source.lstrip('/'))}$ {cible} [L,R=301]"
              for source, cible in redirections()]
    corps_redirections = "\n".join(lignes)

    (RACINE / ".htaccess").write_text(f"""# =============================================
# Art et Confort - configuration Apache (Hostinger)
# Fichier généré par src/build.py — ne pas modifier à la main.
# =============================================

RewriteEngine On

# ---------- HTTPS et domaine canonique ----------
RewriteCond %{{HTTPS}} off
RewriteRule ^(.*)$ https://%{{HTTP_HOST}}/$1 [L,R=301]

RewriteCond %{{HTTP_HOST}} ^www\\.(.+)$ [NC]
RewriteRule ^(.*)$ https://%1/$1 [L,R=301]

# =============================================
# Redirections 301 de l'ancienne structure
# {len(lignes)} règles — voir src/redirections-301.csv
# =============================================
{corps_redirections}

# Tout ce qui traîne encore sous /pages/ remonte à l'accueil plutôt que de finir en 404.
RewriteRule ^pages/?$ / [L,R=301]
RewriteRule ^pages/(.+)$ / [L,R=301]

# ---------- URLs propres ----------
# /installation/ sert installation/index.html ; une URL sans barre finale la reçoit.
RewriteCond %{{REQUEST_FILENAME}} !-f
RewriteCond %{{REQUEST_FILENAME}} !-d
RewriteCond %{{REQUEST_URI}} !\\.[a-zA-Z0-9]{{2,5}}$
RewriteCond %{{REQUEST_URI}} !/$
RewriteRule ^(.*)$ /$1/ [L,R=301]

DirectoryIndex index.html index.php

ErrorDocument 404 /404.html

# =============================================
# Compression
# =============================================
<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/plain text/xml text/css
  AddOutputFilterByType DEFLATE application/javascript application/x-javascript
  AddOutputFilterByType DEFLATE application/json application/xml
  AddOutputFilterByType DEFLATE image/svg+xml
</IfModule>

# =============================================
# Cache navigateur
# =============================================
<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/html "access plus 1 hour"
  ExpiresByType text/css "access plus 1 month"
  ExpiresByType application/javascript "access plus 1 month"
  ExpiresByType image/jpeg "access plus 1 year"
  ExpiresByType image/png "access plus 1 year"
  ExpiresByType image/webp "access plus 1 year"
  ExpiresByType image/svg+xml "access plus 1 year"
  ExpiresByType font/woff2 "access plus 1 year"
</IfModule>

# =============================================
# En-têtes de sécurité
# =============================================
<IfModule mod_headers.c>
  Header set X-Content-Type-Options "nosniff"
  Header set X-Frame-Options "SAMEORIGIN"
  Header set Referrer-Policy "strict-origin-when-cross-origin"
  Header set Permissions-Policy "geolocation=(), microphone=(), camera=()"
</IfModule>

# =============================================
# Fichiers hors ligne : la source du site n'est pas servie
# =============================================
<FilesMatch "\\.(json|py|csv|md|xlsx)$">
  Require all denied
</FilesMatch>
<IfModule mod_rewrite.c>
  RewriteRule ^(src|docs)/ - [F,L]
</IfModule>
""", encoding="utf-8")
    return len(lignes)


PRIORITES = {"accueil": "1.0", "hub": "0.9", "prestation": "0.8", "commune": "0.7", "support": "0.5"}


def ecrire_sitemap(pages):
    entrees = []
    for page in sorted(pages, key=lambda p: (-float(PRIORITES.get(p["gabarit"], "0.5")), p["url"])):
        entrees.append(f"""  <url>
    <loc>{DOMAINE}{page['url']}</loc>
    <lastmod>{DATE_MAJ}</lastmod>
    <changefreq>{'weekly' if page['gabarit'] in ('accueil', 'hub') else 'monthly'}</changefreq>
    <priority>{PRIORITES.get(page['gabarit'], '0.5')}</priority>
  </url>""")

    (RACINE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.w3.org/1999/9/xhtml.xsd">\n'.replace(
            'http://www.w3.org/1999/9/xhtml.xsd', 'http://www.sitemaps.org/schemas/sitemap/0.9')
        + "\n".join(entrees) + "\n</urlset>\n", encoding="utf-8")


def ecrire_robots():
    (RACINE / "robots.txt").write_text(f"""User-agent: *
Allow: /
Disallow: /src/
Disallow: /docs/
Disallow: /contact.php

Sitemap: {DOMAINE}/sitemap.xml
""", encoding="utf-8")


def corps_404(par_slug) -> str:
    """Le contenu de la page « introuvable ». Partagé par les deux sorties :
    le site statique l'enveloppe dans son document, l'extension WordPress dans
    son gabarit. Sans lui, WordPress sert la page d'erreur du thème, qui déballe
    la liste brute des 42 titres et ne ressemble en rien au site."""
    u = lambda slug: par_slug[slug]["url"]
    return f"""<section class="hero" style="padding: 5rem 0;">
 <div class="container">
  <div class="hero-content">
   <h1>Cette page n'existe pas</h1>
   <p>Le site a été réorganisé. La page que vous cherchez a peut-être changé d'adresse. Voici par où reprendre.</p>
   <div class="hero-cta">
    <a class="btn btn-primary" href="{TELEPHONE_LIEN}"><i class="fas fa-phone"></i> {TELEPHONE_AFFICHE}</a>
    <a class="btn btn-secondary" href="{u('contact')}">Demander un devis</a>
   </div>
  </div>
 </div>
</section>
<section class="section">
 <div class="container">
  <div class="cards-grid cards-grid-4">
   <a class="service-card" href="{u('installation')}"><div class="service-card-content"><h3>Installation</h3><p>Chaudière, pompe à chaleur, climatisation, chauffe-eau.</p></div></a>
   <a class="service-card" href="{u('entretien')}"><div class="service-card-content"><h3>Entretien</h3><p>Contrat d'entretien, ramonage, révision annuelle.</p></div></a>
   <a class="service-card" href="{u('depannage')}"><div class="service-card-content"><h3>Dépannage</h3><p>Panne de chauffage, intervention le jour même.</p></div></a>
   <a class="service-card" href="{u('plomberie')}"><div class="service-card-content"><h3>Plomberie</h3><p>Fuite, sanitaire, rénovation de salle de bain.</p></div></a>
  </div>
 </div>
</section>"""


def ecrire_404(entete_html, pied_html, par_slug):
    (RACINE / "404.html").write_text(f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Page introuvable - Art et Confort</title>
<meta name="robots" content="noindex, follow">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" media="print" onload="this.media='all';this.onload=null">
<noscript><link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css"></noscript>
<link rel="icon" href="/images/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/images/favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="/images/favicon-16.png">
<link rel="apple-touch-icon" sizes="180x180" href="/images/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#0490ac">
<link rel="stylesheet" href="/css/style.css">
<link rel="stylesheet" href="/css/gabarits.css">
</head>
<body>
{entete_html}
{corps_404(par_slug)}
{pied_html}
<script src="/js/main.js"></script>
<script src="/js/mesure.js" defer></script>
</body>
</html>
""", encoding="utf-8")


CSS_GABARITS = """/* =============================================================
   Art et Confort — habillage des gabarits.
   Fichier généré par src/build.py : ne pas modifier à la main.

   css/style.css reste la feuille historique du site, intacte.
   Celle-ci n'ajoute que ce que les gabarits livrés à l'audit du
   15/08/2026 réclament et qui n'existait nulle part : le fil
   d'Ariane, les listes de communes, et le vocabulaire du gabarit
   « commune » (services, atouts, avis, questions fréquentes).
   Elle reprend les jetons de style.css — aucune couleur en dur.
   ============================================================= */

/* ---------- Fil d'Ariane ---------- */
.fil-ariane {
  background: #f7f8fa;
  border-bottom: 1px solid #e8eaee;
  font-size: .875rem;
}
.fil-ariane ol {
  list-style: none;
  margin: 0;
  padding: .85rem 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: .45rem;
}
.fil-ariane li { display: flex; align-items: center; gap: .45rem; color: var(--gray-500); }
.fil-ariane li + li::before {
  content: "›";
  color: var(--gray-300);
  margin-right: .1rem;
}
.fil-ariane a { color: var(--gray-500); text-decoration: none; transition: var(--transition); }
.fil-ariane a:hover { color: var(--blue-600); text-decoration: underline; }
.fil-ariane li[aria-current="page"] { color: var(--gray-900); font-weight: 600; }

.footer-communes {
  border-top: 1px solid rgba(255,255,255,.12);
  margin-top: 2.5rem;
  padding-top: 1.75rem;
}
.footer-communes h4 { margin-bottom: .9rem; }
.footer-communes-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: .5rem .35rem;
}
.footer-communes-list li::after { content: "·"; margin-left: .45rem; opacity: .4; }
.footer-communes-list li:last-child::after { content: ""; }
.footer-communes-list a {
  color: rgba(255,255,255,.72);
  text-decoration: none;
  font-size: .875rem;
}
.footer-communes-list a:hover { color: var(--white); text-decoration: underline; }

/* ---------- Listes de communes et de prestations dans le contenu ----------
   Sans ces règles les liens se collaient les uns aux autres : c'est le
   maillage interne des pages de commune, il doit se cliquer. */
.commune-links {
  display: flex;
  flex-wrap: wrap;
  gap: .5rem;
  margin-top: 1.25rem;
}
.commune-link {
  display: inline-flex;
  align-items: center;
  gap: .4rem;
  padding: .4rem .85rem;
  border-radius: var(--radius-full);
  background: var(--blue-50);
  border: 1px solid var(--blue-100);
  color: var(--blue-700);
  font-size: .8125rem;
  font-weight: 500;
  line-height: 1.4;
  text-decoration: none;
  transition: var(--transition);
}
a.commune-link:hover {
  background: var(--blue-600);
  border-color: var(--blue-600);
  color: var(--white);
  transform: translateY(-1px);
  box-shadow: var(--shadow-sm);
}
.commune-links--inline { margin-top: 1rem; gap: .4rem; }
.commune-links--inline .commune-link {
  padding: .3rem .7rem;
  font-size: .78125rem;
  background: var(--gray-50);
  border-color: var(--gray-200);
  color: var(--gray-600);
}
.commune-link--soon {
  background: var(--gray-100);
  border-color: var(--gray-200);
  color: var(--gray-400);
  cursor: default;
}
.commune-link--all {
  background: transparent;
  border-color: var(--blue-300);
  color: var(--blue-600);
  font-weight: 600;
}

/* ---------- Gabarit commune : les quatre métiers ---------- */
.services-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 1.25rem;
}
.services-grid .service-card { cursor: default; }
.services-grid .service-card:hover { transform: none; box-shadow: var(--shadow-sm); border-color: var(--gray-200); }
.services-grid .service-card h3 { margin-top: 0; font-size: 1.15rem; color: var(--gray-900); }
.services-grid .service-card p { font-size: .9rem; color: var(--gray-500); }
.service-icon {
  width: 52px;
  height: 52px;
  border-radius: var(--radius-lg);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 1.25rem;
  font-size: 1.25rem;
  background: var(--blue-100);
  color: var(--blue-700);
}
.service-link {
  display: inline-flex;
  align-items: center;
  gap: .5rem;
  margin-top: 1.25rem;
  font-size: .875rem;
  font-weight: 600;
  color: var(--blue-600);
  text-decoration: none;
  transition: var(--transition);
}
.service-link:hover { gap: .8rem; color: var(--blue-500); }
.service-link i { font-size: .75rem; }

/* ---------- Atouts ---------- */
.features-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 1.5rem 2rem;
}
.feature-item {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
}
.feature-item > i {
  flex: 0 0 auto;
  width: 42px;
  height: 42px;
  border-radius: var(--radius);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--blue-100);
  color: var(--blue-700);
  font-size: 1rem;
}
.feature-item h4 { margin: 0 0 .35rem; font-size: 1rem; color: var(--gray-900); }
.feature-item p { margin: 0; font-size: .9rem; color: var(--gray-500); }

.feature-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-xl);
  padding: 1.75rem;
  box-shadow: var(--shadow-sm);
}
.feature-card h3, .feature-card h4 { margin-top: 0; color: var(--gray-900); }
.feature-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-lg);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 1.1rem;
  font-size: 1.15rem;
  background: var(--blue-100);
  color: var(--blue-700);
}

.content-block { max-width: 780px; margin: 0 auto; }
.content-block h3 { margin-top: 2rem; }
.content-block > *:first-child { margin-top: 0; }

.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 1.25rem;
}

/* ---------- Chiffres ---------- */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 1.5rem;
  text-align: center;
}

/* ---------- Avis ---------- */
.testimonials-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 1.25rem;
}
.testimonial {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-xl);
  padding: 1.75rem;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: .85rem;
}
.testimonial p { margin: 0; color: var(--gray-600); font-style: italic; }
.testimonial .stars { color: var(--amber-400); font-size: .9rem; letter-spacing: .1em; }
.testimonial .author {
  margin-top: auto;
  font-weight: 600;
  font-size: .875rem;
  color: var(--gray-900);
  font-style: normal;
}

/* ---------- Questions fréquentes ---------- */
.faq-list { display: flex; flex-direction: column; gap: .75rem; max-width: 820px; margin: 0 auto; }
.faq-item {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: var(--radius-lg);
  padding: 1.35rem 1.5rem;
  box-shadow: var(--shadow-xs);
}
.faq-question {
  margin: 0 0 .6rem;
  font-size: 1rem;
  font-weight: 600;
  color: var(--gray-900);
  line-height: 1.45;
}
.faq-answer { margin: 0; font-size: .925rem; color: var(--gray-600); }

/* ---------- Boutons et appels manquants ---------- */
.hero-cta { display: flex; gap: .75rem; flex-wrap: wrap; }
.btn-outline {
  background: transparent;
  color: var(--blue-600);
  border: 1px solid var(--blue-300);
}
.btn-outline:hover {
  background: var(--blue-50);
  border-color: var(--blue-600);
  color: var(--blue-700);
  transform: translateY(-1px);
}

/* ---------- Accordéon : le conteneur manquait ---------- */
.accordion { max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: .75rem; }

/* ---------- Suite du réagencement du plan de page ----------
   Les chiffres des bandeaux ne sont plus des <h3> et les titres de colonne du
   pied de page sont passés en <h3> : le plan descend enfin marche par marche.
   Ces règles reprennent, à l'identique, l'allure qu'ils avaient. */
.stat-item .stat-value {
  font-size: 2.25rem;
  font-weight: 800;
  margin: 0;
  letter-spacing: -0.03em;
  line-height: 1;
  background: linear-gradient(135deg, var(--blue-500), var(--cyan-400));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.section-dark .stat-item .stat-value {
  background: linear-gradient(135deg, var(--blue-400), var(--cyan-400));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.footer h3 {
  color: var(--white);
  font-size: .85rem;
  margin-bottom: 1.25rem;
  margin-top: 0;
  text-transform: uppercase;
  letter-spacing: 1.5px;
  font-weight: 600;
}
.feature-item h3 { margin: 0 0 .35rem; font-size: 1rem; color: var(--gray-900); }

/* ---------- Contraste ----------
   Relevé au contrôle d'accessibilité : ces trois teintes passaient sous le
   seuil lisible (4,5:1) sur fond clair, en petit corps. Même bleu, un cran
   plus foncé : rien ne change à l'œil, tout le monde peut lire. */
.fil-ariane li,
.fil-ariane a { color: var(--gray-600); }             /* 4,5 → 7,0 sur #f7f8fa */
.section-header .subtitle,
.service-link { color: var(--blue-800); }             /* 3,8 → 6,5 sur blanc */
.service-link:hover { color: var(--blue-700); }
.commune-link--soon { color: var(--gray-600); }       /* 2,3 → 7,0 sur #f1f5f9 */

/* Le pied de page et la barre d'appel mobile étaient dans le même cas : texte
   trop pâle sur fond sombre, et blanc sur un bleu trop clair. Un cran d'écart,
   la teinte ne bouge pas. */
.footer p,
.footer-links a,
.footer-contact-item,
.footer-contact-item a,
.footer-bottom,
.footer-bottom a,
.footer-bottom time,
.footer-communes-list a { color: var(--gray-400); }   /* 3,8 → 7,0 sur #0f172a */
.footer-links a:hover,
.footer-contact-item a:hover,
.footer-bottom a:hover,
.footer-communes-list a:hover { color: var(--white); }
.mobile-phone-sticky .sticky-devis { background: var(--blue-800); }  /* 3,8 → 7,8 */

/* ---------- Le logo du pied de page ----------
   La feuille historique repeint le logo du pied de page avec
   « brightness(0) invert(1) ». Le filtre suppose un fond transparent ; celui du
   logo est blanc et opaque, si bien qu'il repeignait le fond en blanc lui aussi
   et que le pied de page affichait un carré blanc plein sur les 42 pages.
   images/logo-pied.png est déjà blanc sur fond transparent : plus de filtre. */
.footer .logo-img,
.logo-img--footer { filter: none; }

/* ---------- Cibles tactiles ----------
   Relevé sur les 42 pages en mobile : le bouton du menu mesurait 30 × 30 px,
   le fil d'Ariane 42 × 21, les puces de maillage 27 px de haut. En dessous de
   44 px, un doigt vise à côté. Ce sont les liens qui mènent aux pages qui
   signent : on ne les rate pas. */
@media (max-width: 768px) {
  .mobile-toggle {
    min-width: 44px;
    min-height: 44px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .fil-ariane ol { padding: .35rem 0; }
  .fil-ariane li { min-height: 44px; align-items: center; }
  .fil-ariane a {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
    padding: 0 .15rem;
  }
  .commune-link { min-height: 44px; padding: .6rem 1rem; }
  .commune-links--inline .commune-link { min-height: 44px; padding: .5rem .85rem; }
  .footer-links a,
  .footer-communes-list a,
  .footer-contact-item a,
  .footer-bottom a,
  .service-link {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
  }
  .footer-links li { margin-bottom: 0; }
  .footer-bottom p { line-height: 2.4; }
  /* Les boutons des cartes — « En savoir plus », « Chaudière en panne » —
     mesuraient 30 px de haut. Ce sont eux qui mènent aux pages de prestation. */
  .btn-sm { min-height: 44px; }
}

/* ---------- Longueur de ligne ----------
   Les réponses aux questions fréquentes couraient sur 97 caractères en
   ordinateur ; au-delà de 85, l'œil perd le début de la ligne suivante. Le
   reste du site tient déjà dans ses colonnes. */
.accordion-content p,
.accordion-content li,
.accordion-body p,
.accordion-body li,
.faq-answer { max-width: 68ch; }

/* Les paragraphes posés seuls dans une section couraient sur toute la largeur
   du conteneur — jusqu'à 125 caractères. Les bandeaux sont exclus : leur texte
   d'accroche est court et centré, il n'a pas ce défaut. */
main section:not([class*="hero"]) > .container > p,
main section:not([class*="hero"]) > .container > ul,
main .page-content > p { max-width: 68ch; }

@media (max-width: 640px) {
  .fil-ariane { font-size: .8125rem; }
  .fil-ariane ol { padding: .7rem 0; }
  .features-grid, .services-grid, .testimonials-grid, .card-grid { grid-template-columns: 1fr; }
  .stats-grid { grid-template-columns: repeat(2, 1fr); }
}
"""


def ecrire_css_gabarits():
    """L'habillage des gabarits vit dans son propre fichier : css/style.css,
    écrite à la main, n'est jamais touchée par le générateur."""
    (RACINE / "css" / "gabarits.css").write_text(CSS_GABARITS, encoding="utf-8")


# --------------------------------------------------------------------------- #
# Contrôle
# --------------------------------------------------------------------------- #

# Largeur de chaque caractère en Arial, pour une taille de police de 1000 px.
# Relevée une fois dans un navigateur : Arial a des largeurs fixes, elles se
# remettent à l'échelle proportionnellement. Sert à mesurer un titre et un
# résumé comme Google les affiche — c'est en pixels que la coupe se joue, pas
# en nombre de caractères.
LARGEURS_ARIAL = {}
for _largeur, _caracteres in {
    0: "\xad",
    191: "'",
    222: "ijl‘’",
    260: "|¦",
    278: " !,./:;I[\\]ft\xa0ÌÍÎÏìíîï",
    333: "()-`r¡¨²³´·¸¹“”",
    334: "{}",
    355: '"',
    365: "º", 370: "ª", 389: "*", 400: "°", 469: "^",
    500: "Jcksvxyzçýÿ",
    537: "¶", 549: "±÷", 552: "¯",
    556: "#$0123456789?L_abdeghnopqu¢£¤¥§«»àáâãäåèéêëðñòóôõöùúûüþ–€",
    576: "µ", 584: "+<=>~¬×",
    611: "FTZ¿ßø",
    667: "&ABEKPSVXYÀÁÂÃÄÅÈÉÊËÝÞŸ",
    722: "CDHNRUwÇÐÑÙÚÛÜ",
    737: "©®",
    778: "GOQÒÓÔÕÖØ",
    833: "Mm", 834: "¼½¾", 889: "%æ", 944: "Wœ",
    1000: "ÆŒ—…", 1015: "@",
}.items():
    for _c in _caracteres:
        LARGEURS_ARIAL[_c] = _largeur

# Ce que Google affiche avant de couper, sur ordinateur.
LARGEUR_TITRE_MAX = 580
LARGEUR_RESUME_MAX = 985


def largeur_px(texte: str, taille: int) -> int:
    """La largeur du texte en pixels, rendu en Arial à cette taille."""
    defaut = LARGEURS_ARIAL["a"]
    return round(sum(LARGEURS_ARIAL.get(c, defaut) for c in texte) * taille / 1000)


def balises_trop_larges(pages):
    """Un titre ou un résumé coupé par Google, c'est une promesse tronquée dans
    la page de résultats. L'audit du 15/08/2026 relevait 32 titres et 32 résumés
    au-delà de la limite : ce contrôle interdit d'y revenir."""
    problemes = []
    for page in pages:
        titre = largeur_px(page["seo"]["title"], 20)
        resume = largeur_px(page["seo"]["description"], 14)
        if titre > LARGEUR_TITRE_MAX:
            problemes.append(f"{page['url']} : titre à {titre} px (max {LARGEUR_TITRE_MAX})")
        if resume > LARGEUR_RESUME_MAX:
            problemes.append(f"{page['url']} : résumé à {resume} px (max {LARGEUR_RESUME_MAX})")
    return problemes


def classes_sans_style(pages):
    """Une classe employée dans le contenu mais absente des feuilles de style,
    c'est un bloc qui s'affiche nu. C'est ce qui arrivait aux 12 pages de
    commune : leur gabarit était livré, son habillage non."""
    css = "".join((RACINE / "css" / f).read_text(encoding="utf-8")
                  for f in ("style.css", "gabarits.css"))
    definies = set(re.findall(r"\.([A-Za-z][A-Za-z0-9_-]*)", css))

    orphelines = {}
    for page in pages:
        if not page["chemin"].exists():
            continue
        html = page["chemin"].read_text(encoding="utf-8")
        for attribut in re.findall(r'class="([^"]+)"', html):
            for classe in attribut.split():
                if classe.startswith(("fa-", "fas", "far", "fab")) or classe in definies:
                    continue
                orphelines.setdefault(classe, page["url"])

    return [f"classe sans style : .{c} (ex. {u})" for c, u in sorted(orphelines.items())]


def controler(pages):
    problemes = []
    urls_connues = {p["url"] for p in pages}
    urls_connues |= {"/", "/sitemap.xml", "/robots.txt", "/404.html", "/contact.php",
                     "/site.webmanifest"}
    canoniques = {}

    for page in pages:
        fichier = page["chemin"]
        if not fichier.exists():
            problemes.append(f"page absente sur disque : {page['url']}")
            continue
        html = fichier.read_text(encoding="utf-8")

        if "/pages/" in html:
            restes = set(re.findall(r"/pages/[A-Za-z0-9._-]+", html))
            problemes.append(f"{page['url']} : ancienne URL restante {sorted(restes)[:3]}")

        if "&lt;!--" in html:
            problemes.append(f"{page['url']} : consigne de rédaction visible à l'écran")

        if "Voir tout le " in html:
            problemes.append(f"{page['url']} : libellé de lien fautif « Voir tout le … »")

        canon = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        if not canon:
            problemes.append(f"{page['url']} : pas de canonical")
        else:
            canoniques.setdefault(canon.group(1), []).append(page["url"])

        for bloc in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                json.loads(bloc)
            except json.JSONDecodeError as e:
                problemes.append(f"{page['url']} : JSON-LD invalide ({e})")

        if html.count("<h1") != 1:
            problemes.append(f"{page['url']} : {html.count('<h1')} balise(s) h1")

        ouvrantes = re.findall(r"<h([1-6])[^>]*>", html)
        fermantes = re.findall(r"</h([1-6])>", html)
        if ouvrantes != fermantes:
            problemes.append(f"{page['url']} : balises de titre désappariées")
        precedent = 0
        for niveau in map(int, ouvrantes):
            if precedent and niveau > precedent + 1:
                problemes.append(f"{page['url']} : plan de page, saut de h{precedent} à h{niveau}")
                break
            precedent = niveau

        if "<main" not in html:
            problemes.append(f"{page['url']} : pas de repère <main>")

        for lien in set(re.findall(r'href="(/[^"#?]*)"', html)):
            if lien.startswith(("/images/", "/css/", "/js/")):
                if not (RACINE / lien.lstrip("/")).exists():
                    problemes.append(f"{page['url']} : fichier absent {lien}")
            elif lien not in urls_connues:
                problemes.append(f"{page['url']} : lien interne inconnu {lien}")

        for src in set(re.findall(r'src="(/images/[^"]+)"', html)) | set(
                re.findall(r"url\('(/images/[^']+)'\)", html)):
            if not (RACINE / src.lstrip("/")).exists():
                problemes.append(f"{page['url']} : image absente {src}")

    for url, sources in canoniques.items():
        if len(sources) > 1:
            problemes.append(f"canonical en double {url} ← {sources}")

    problemes += classes_sans_style(pages)
    problemes += balises_trop_larges(pages)

    # Toute page doit être atteignable depuis l'accueil ou le pied de page.
    tous_liens = set()
    for page in pages:
        if page["chemin"].exists():
            tous_liens |= set(re.findall(r'href="(/[^"#?]*)"', page["chemin"].read_text(encoding="utf-8")))
    for page in pages:
        if page["url"] != "/" and page["url"] not in tous_liens:
            problemes.append(f"page orpheline (aucun lien du site n'y mène) : {page['url']}")

    return problemes


# --------------------------------------------------------------------------- #

def main():
    parseur = argparse.ArgumentParser(description="Génère le site art-et-confort.com")
    parseur.add_argument("--check", action="store_true", help="contrôle le site après génération")
    args = parseur.parse_args()

    site, pages, par_slug = charger()
    table = table_de_reecriture(pages)

    for repertoire in RACINES_GENEREES:
        shutil.rmtree(RACINE / repertoire, ignore_errors=True)

    entete_html = entete(pages, par_slug)
    pied_html = pied(pages, par_slug)

    for page in pages:
        page["chemin"].parent.mkdir(parents=True, exist_ok=True)
        page["chemin"].write_text(
            rendre(page, site, pages, par_slug, table, entete_html, pied_html), encoding="utf-8")

    nb_redirections = ecrire_htaccess(pages)
    ecrire_sitemap(pages)
    ecrire_robots()
    ecrire_404(entete_html, pied_html, par_slug)
    ecrire_css_gabarits()

    gabarits = {}
    for page in pages:
        gabarits[page["gabarit"]] = gabarits.get(page["gabarit"], 0) + 1

    print(f"{len(pages)} pages générées : " + ", ".join(f"{n} {g}" for g, n in sorted(gabarits.items())))
    print(f"{nb_redirections} redirections 301 dans .htaccess")
    print(f"css/gabarits.css, sitemap.xml, robots.txt, 404.html écrits — mise à jour {DATE_MAJ}")

    if sections_retirees:
        print(f"\n{len(sections_retirees)} section(s) non publiée(s), en attente de matière "
              f"de l'artisan (3 chantiers réels + photo par commune) :")
        for url, titre in sections_retirees:
            print(f"  - {url} → « {titre} »")

    if args.check:
        problemes = controler(pages)
        if problemes:
            print(f"\n{len(problemes)} problème(s) :")
            for p in problemes:
                print("  -", p)
            return 1
        print("\nContrôle : aucun problème.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
