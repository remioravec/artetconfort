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

import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow est nécessaire : pip install Pillow")

RACINE = Path(__file__).resolve().parent.parent
IMAGES = RACINE / "images"

QUALITE_WEBP = 82
LARGEUR_MAX = 1600          # au-delà, aucune page du site n'affiche l'image en entier
HAUTEUR_LOGO_ENTETE = 96    # 48 px d'affichage, en double densité
TAILLE_ICONE = 180          # icône d'onglet et raccourci mobile

# Sur ces photos-là, le JPEG d'origine est déjà bien compressé : le WebP en
# ressort plus lourd. En dessous de ce gain, on garde l'original seul — un
# fichier de plus qui ne fait rien gagner n'a rien à faire en ligne.
GAIN_MINIMAL = 8            # en pourcentage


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


def logo_leger():
    """L'en-tête et le pied de page tirent un logo à leur taille, pas le
    fichier de 266 Ko prévu pour la fiche d'établissement."""
    source = IMAGES / "logo.png"
    if not source.exists():
        return

    for nom, hauteur in (("logo-entete.png", HAUTEUR_LOGO_ENTETE), ("favicon.png", TAILLE_ICONE)):
        cible = IMAGES / nom
        if not a_refaire(source, cible):
            continue
        with Image.open(source) as image:
            image = image.convert("RGBA")
            largeur = round(image.width * hauteur / image.height)
            if nom == "favicon.png":
                largeur = hauteur = TAILLE_ICONE
                image = image.copy()
                image.thumbnail((TAILLE_ICONE, TAILLE_ICONE), Image.LANCZOS)
            else:
                image = image.resize((largeur, hauteur), Image.LANCZOS)
            image.save(cible, "PNG", optimize=True)
        print(f"  {nom:<24} {cible.stat().st_size // 1024} Ko")


def main():
    if not IMAGES.is_dir():
        sys.exit(f"{IMAGES} introuvable")

    print("Logo :")
    logo_leger()

    print("WebP :")
    avant = apres = 0
    faits = ignores = 0
    for source in sorted(IMAGES.iterdir()):
        if source.suffix.lower() not in (".jpg", ".jpeg", ".png"):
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
