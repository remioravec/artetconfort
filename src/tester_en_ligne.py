#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Contrôle du site une fois en ligne.

À lancer juste après la mise en ligne, puis à chaque bascule de domaine. Il
vérifie, sur le site réel, les quatre points qui font tomber un trafic quand
une structure d'URL change :

  1. les 43 redirections répondent en 301 vers la bonne URL, en un seul saut ;
  2. les 42 pages répondent en 200 ;
  3. chaque page porte la balise canonique attendue ;
  4. le plan du site et le fichier robots sont lisibles.

    python3 src/tester_en_ligne.py                          # sur art-et-confort.com
    python3 src/tester_en_ligne.py https://new.exemple.com  # sur un autre domaine

Sort en code 1 si quoi que ce soit cloche : utilisable tel quel dans une
vérification automatique.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOMAINE_PAR_DEFAUT = "https://art-et-confort.com"
DELAI = 20

VERT, ROUGE, GRIS, FIN = "\033[32m", "\033[31m", "\033[90m", "\033[0m"


class SansRedirection(urllib.request.HTTPRedirectHandler):
    """On veut voir la redirection, pas la suivre : c'est son code et sa
    destination qui nous intéressent."""
    def redirect_request(self, *args, **kwargs):
        return None


ouvreur = urllib.request.build_opener(SansRedirection)
ouvreur.addheaders = [("User-Agent", "art-et-confort/controle-mise-en-ligne")]


def appeler(url: str):
    """Renvoie (code, destination, corps). Ne lève pas : un site en panne est
    un résultat de test, pas une erreur de script."""
    try:
        with ouvreur.open(url, timeout=DELAI) as reponse:
            return reponse.status, reponse.headers.get("Location", ""), reponse.read().decode(
                "utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", ""), ""
    except Exception as e:
        return 0, str(e), ""


def main():
    base = (sys.argv[1] if len(sys.argv) > 1 else DOMAINE_PAR_DEFAUT).rstrip("/")
    donnees = json.loads((RACINE / "src" / "contenu.json").read_text(encoding="utf-8"))
    pages = donnees["pages"]

    echecs = []

    def verdict(ok, libelle, detail=""):
        if ok:
            print(f"  {VERT}✓{FIN} {libelle}")
        else:
            print(f"  {ROUGE}✗{FIN} {libelle} {GRIS}{detail}{FIN}")
            echecs.append(libelle)

    print(f"\nContrôle de {base}\n")

    print("1 · Les redirections de l'ancienne structure")
    lignes = (RACINE / "src" / "redirections-301.csv").read_text(encoding="utf-8").splitlines()[1:]
    for ligne in lignes:
        if not ligne.strip():
            continue
        source, cible, _ = ligne.split(";")
        code, destination, _ = appeler(base + source)
        arrivee = destination.replace(base, "") or destination
        verdict(code == 301 and arrivee == cible, source,
                f"→ {code} {arrivee or '(rien)'}, attendu 301 {cible}")

    print("\n2 · Les pages, et leur balise canonique")
    for page in pages:
        url = page["seo"]["canonical"].replace("https://art-et-confort.com", "")
        code, _, corps = appeler(base + url)
        if code != 200:
            verdict(False, url, f"→ {code}")
            continue
        canonique = re.search(r'<link rel="canonical" href="([^"]+)"', corps)
        attendue = page["seo"]["canonical"]
        if not (canonique and canonique.group(1) == attendue):
            verdict(False, url,
                    f"canonique {canonique.group(1) if canonique else '(absente)'}, attendue {attendue}")
            continue

        # Un « u00e9 » à l'écran, c'est un accent perdu en route : WordPress
        # retire les antislashes de ce qu'on range en base, et « é »
        # devient « u00e9 ». Le fil d'Ariane en avait souffert.
        #
        # On ne regarde que ce qui s'affiche : dans un <script>, « é » est
        # un échappement JSON parfaitement normal, et plusieurs extensions en
        # écrivent. Le chercher là donnerait une alerte sur chaque page.
        visible = re.sub(r"<script\b.*?</script>", " ", corps, flags=re.S | re.I)
        accents = re.findall(r"(?<!\\)u00[0-9a-f]{2}", visible)
        verdict(not accents, url, f"accent cassé à l'écran : {sorted(set(accents))[:3]}")

    print("\n3 · Le plan du site et le fichier robots")
    code, _, corps = appeler(base + "/sitemap.xml")
    verdict(code == 200 and corps.count("<url>") == len(pages),
            "/sitemap.xml", f"→ {code}, {corps.count('<url>')} URLs, attendu {len(pages)}")
    code, _, corps = appeler(base + "/robots.txt")
    verdict(code == 200 and "sitemap.xml" in corps.lower(), "/robots.txt", f"→ {code}")

    total = len(lignes) + len(pages) + 2
    print()
    if echecs:
        print(f"{ROUGE}{len(echecs)} contrôle(s) en échec sur {total}.{FIN}")
        return 1
    print(f"{VERT}Les {total} contrôles passent. Le site est en ligne et bien branché.{FIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
