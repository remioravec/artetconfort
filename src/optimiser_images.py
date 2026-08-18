#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Allègement des images — ticket « Alléger les images des pages de prestation »
de la roadmap technique du 15/08/2026.

Deux choses, et rien d'autre :

1. Une version WebP à côté de chaque JPEG et de chaque PNG. L'original reste :
   le générateur sert le WebP aux navigateurs qui le lisent et l'original aux
   autres, via <picture>. Aucun risque d'écran blanc.

2. Un logo à la taille où il s'affiche. Le fichier d'origine fait 1079 × 1080
   pour une image affichée en 180 × 48 dans l'en-tête : il était téléchargé en
   entier sur chacune des 42 pages. On en tire une version d'en-tête et une
   icône d'onglet. logo.png reste intact — c'est lui que Google lit dans la
   fiche d'établissement.

    python3 src/optimiser_images.py

Relançable : les fichiers déjà à jour ne sont pas recalculés.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.exit("Pillow est nécessaire : pip install Pillow")

RACINE = Path(__file__).resolve().parent.parent
IMAGES = RACINE / "images"

QUALITE_WEBP = 82
LARGEUR_MAX = 1600          # au-delà, aucune page du site n'affiche l'image en entier
HAUTEUR_LOGO_ENTETE = 96    # 48 px d'affichage, en double densité

# Sur ces photos-là, le JPEG d'origine est déjà bien compressé : le WebP en
# ressort plus lourd. En dessous de ce gain, on garde l'original seul — un
# fichier de plus qui ne fait rien gagner n'a rien à faire en ligne.
GAIN_MINIMAL = 8            # en pourcentage

# Les icônes d'onglet sont déclarées en PNG dans les balises <link> : aucun
# navigateur n'ira chercher leur version WebP. On ne la produit pas.
SANS_WEBP = {"favicon-16.png", "favicon-32.png", "apple-touch-icon.png",
             "icone-192.png", "icone-512.png"}


def a_refaire(source: Path, cible: Path) -> bool:
    return not cible.exists() or cible.stat().st_mtime < source.stat().st_mtime


def en_webp(source: Path) -> tuple[int, int] | None:
    cible = source.with_suffix(".webp")
    if not a_refaire(source, cible):
        return None

    with Image.open(source) as image:
        if image.width > LARGEUR_MAX:
            hauteur = round(image.height * LARGEUR_MAX / image.width)
            image = image.resize((LARGEUR_MAX, hauteur), Image.LANCZOS)
        if image.mode in ("P", "LA"):
            image = image.convert("RGBA")
        image.save(cible, "WEBP", quality=QUALITE_WEBP, method=6)

    poids_source, poids_webp = source.stat().st_size, cible.stat().st_size
    if poids_webp > poids_source * (1 - GAIN_MINIMAL / 100):
        cible.unlink()
        return None

    return poids_source, poids_webp


def cadre_utile(image: Image.Image, seuil: int = 246):
    """Le cadre du dessin, marges blanches retirées. Le fichier d'origine est un
    carré de 1080 px dont le logo n'occupe que la bande centrale : posé tel quel,
    il s'affiche minuscule au milieu de beaucoup de vide."""
    gris = image.convert("L").point(lambda v: 255 if v < seuil else 0)
    return gris.getbbox() or (0, 0, image.width, image.height)


def logo_leger():
    """Deux logos, tirés du même fichier.

    logo-entete.png : recadré sur le dessin, à la taille où il s'affiche. Le
    fichier d'origine fait 266 Ko pour 180 px de large à l'écran.

    logo-pied.png : le même, en blanc sur fond transparent. Le pied de page est
    sombre, et la feuille de style y appliquait « brightness(0) invert(1) » à un
    logo dont le fond est blanc opaque : le filtre repeignait le fond en blanc
    aussi, et le pied de page affichait un carré blanc plein sur les 42 pages.
    Un logo déjà blanc, à fond transparent, n'a plus besoin de filtre.
    """
    source = IMAGES / "logo.png"
    if not source.exists():
        return

    with Image.open(source) as brut:
        dessin = brut.convert("RGBA").crop(cadre_utile(brut))

        largeur = round(dessin.width * HAUTEUR_LOGO_ENTETE / dessin.height)
        entete = dessin.resize((largeur, HAUTEUR_LOGO_ENTETE), Image.LANCZOS)
        entete.save(IMAGES / "logo-entete.png", "PNG", optimize=True)

        # Le blanc devient transparent, le reste devient blanc : l'opacité suit
        # la densité du trait, donc les bords restent nets.
        densite = dessin.convert("L").point(lambda v: 255 - v)
        pied = Image.new("RGBA", dessin.size, (255, 255, 255, 0))
        pied.putalpha(densite)
        pied.paste(Image.new("RGBA", dessin.size, (255, 255, 255, 255)), (0, 0), densite)
        pied.resize((largeur, HAUTEUR_LOGO_ENTETE), Image.LANCZOS).save(
            IMAGES / "logo-pied.png", "PNG", optimize=True)

    for nom in ("logo-entete.png", "logo-pied.png"):
        taille = Image.open(IMAGES / nom).size
        print(f"  {nom:<24} {(IMAGES / nom).stat().st_size // 1024 or 1} Ko  "
              f"{taille[0]}x{taille[1]}")


# --------------------------------------------------------------------------- #
# L'icône d'onglet
# --------------------------------------------------------------------------- #

TEAL = (4, 144, 172)        # --blue-600 de la charte

# Le logo est un mot écrit sur fond blanc : réduit à 16 px, il ne donne qu'une
# tache grise. On garde la seule chose qui tienne à cette taille — la vague — et
# on la pose en blanc sur une tuile aux couleurs de la marque. La tuile est ce
# qui rend l'icône lisible aussi bien sur un onglet clair que sur un onglet
# sombre : un mark transparent disparaîtrait sur l'un des deux.
DECOUPE_VAGUE = (0.14, 0.24, 0.78, 0.50)   # en proportion du logo
PART_DE_LA_TUILE = 0.76                    # largeur occupée par la vague
RAYON = 0.22                               # coins arrondis


def masque_de_la_vague():
    source = Image.open(IMAGES / "logo.png").convert("RGB")
    largeur, hauteur = source.size
    g, h, d, b = DECOUPE_VAGUE
    vague = source.crop((int(largeur * g), int(hauteur * h),
                         int(largeur * d), int(hauteur * b)))

    # Tout ce qui n'est pas blanc appartient à la vague.
    masque = vague.convert("L").point(lambda v: 255 if v < 225 else 0).convert("L")
    return masque.crop(masque.getbbox())


def icone(masque, taille: int, epaissir: int = 0) -> Image.Image:
    """La tuile, dessinée huit fois trop grand puis réduite : les bords sont
    nets et la vague ne bave pas."""
    grand = taille * 8
    carte = Image.new("RGBA", (grand, grand), (0, 0, 0, 0))
    ImageDraw.Draw(carte).rounded_rectangle(
        [0, 0, grand - 1, grand - 1], radius=int(grand * RAYON), fill=TEAL + (255,))

    large = int(grand * PART_DE_LA_TUILE)
    haut = max(1, round(masque.height * large / masque.width))
    forme = masque.resize((large, haut), Image.LANCZOS)
    if epaissir:
        forme = forme.filter(ImageFilter.MaxFilter(epaissir))

    blanc = Image.new("RGBA", (large, haut), (255, 255, 255, 255))
    carte.paste(blanc, ((grand - large) // 2, (grand - haut) // 2), forme)

    return carte.resize((taille, taille), Image.LANCZOS)


def jeu_dicones():
    """Les cinq fichiers que réclament les navigateurs et les téléphones, plus
    le manifeste qui les déclare."""
    masque = masque_de_la_vague()

    # En 16 px, le trait de la vague passe sous le pixel : on l'épaissit un peu.
    # Au-delà, il se tient tout seul.
    fichiers = {
        "favicon-16.png": icone(masque, 16, epaissir=9),
        "favicon-32.png": icone(masque, 32),
        "apple-touch-icon.png": icone(masque, 180),
        "icone-192.png": icone(masque, 192),
        "icone-512.png": icone(masque, 512),
    }
    for nom, image in fichiers.items():
        image.save(IMAGES / nom, "PNG", optimize=True)
        print(f"  {nom:<24} {(IMAGES / nom).stat().st_size // 1024 or 1} Ko")

    # favicon.ico porte les trois tailles que réclament les vieux navigateurs et
    # les favoris du bureau. C'est aussi le fichier que le navigateur demande de
    # lui-même à la racine du domaine.
    ico = IMAGES / "favicon.ico"
    icone(masque, 48).save(ico, "ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    print(f"  {'favicon.ico':<24} {ico.stat().st_size // 1024 or 1} Ko  (16, 32 et 48 px)")


def manifeste(chemin_base: str = "/images"):
    """Le manifeste : ce que voit un téléphone qui ajoute le site à son écran."""
    return json.dumps({
        "name": "Art et Confort — plombier chauffagiste",
        "short_name": "Art et Confort",
        "description": "Plombier chauffagiste certifié RGE à Lens et Béthune.",
        "start_url": "/",
        "display": "browser",
        "background_color": "#ffffff",
        "theme_color": "#0490ac",
        "lang": "fr-FR",
        "icons": [
            {"src": f"{chemin_base}/icone-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": f"{chemin_base}/icone-512.png", "sizes": "512x512", "type": "image/png",
             "purpose": "any maskable"},
        ],
    }, ensure_ascii=False, indent=1)


def main():
    if not IMAGES.is_dir():
        sys.exit(f"{IMAGES} introuvable")

    print("Icône d'onglet :")
    jeu_dicones()
    (RACINE / "site.webmanifest").write_text(manifeste(), encoding="utf-8")
    print("  site.webmanifest écrit")

    print("Logo :")
    logo_leger()

    print("WebP :")
    avant = apres = 0
    faits = ignores = 0
    for source in sorted(IMAGES.iterdir()):
        if source.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        if source.name in SANS_WEBP:
            continue
        resultat = en_webp(source)
        if resultat is None:
            ignores += 1
            continue
        poids_source, poids_webp = resultat
        avant += poids_source
        apres += poids_webp
        faits += 1

    if faits:
        gain = 100 - round(apres * 100 / avant)
        print(f"  {faits} image(s) converties : {avant // 1024} Ko → {apres // 1024} Ko "
              f"({gain} % de moins)")
    if ignores:
        print(f"  {ignores} déjà à jour")

    total = sum(f.stat().st_size for f in IMAGES.iterdir() if f.is_file())
    print(f"\nDossier images : {total // 1024} Ko")


if __name__ == "__main__":
    main()
