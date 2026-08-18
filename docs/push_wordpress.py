#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
push_wordpress.py — crée/met à jour les 42 pages d'Art et Confort dans WordPress
via l'API REST, à partir de contenu-wordpress.json.

Idempotent : une page déjà créée (repérée par son slug) est mise à jour, jamais dupliquée.
Rien n'est supprimé. Un état local (etat-wordpress.json) garde la correspondance slug → ID.

Prérequis côté WordPress
  1. Un identifiant d'application : Utilisateurs → Profil → Mots de passe d'application
  2. Permaliens en « Titre de la publication »
  3. Extension SEO installée (Rank Math ou Yoast) — sinon le titre et le résumé
     sont posés en méta brutes et l'extension les reprendra à l'activation

Usage
  export WP_URL="https://new.art-et-confort.com"
  export WP_USER="remi"
  export WP_APP_PASSWORD="xxxx xxxx xxxx xxxx xxxx xxxx"
  python3 push_wordpress.py --dry-run          # simulation, aucun appel d'écriture
  python3 push_wordpress.py                    # création / mise à jour
  python3 push_wordpress.py --only commune     # un seul gabarit
  python3 push_wordpress.py --redirections     # sort le CSV de redirections 301
"""
import argparse, base64, json, os, sys, time

try:
    import requests
except ImportError:
    sys.exit("pip install requests")

WP   = os.environ.get("WP_URL", "").rstrip("/")
USER = os.environ.get("WP_USER", "")
PWD  = os.environ.get("WP_APP_PASSWORD", "")
API  = WP + "/wp-json/wp/v2"
ETAT = "etat-wordpress.json"

def auth():
    t = base64.b64encode(f"{USER}:{PWD}".encode()).decode()
    return {"Authorization": "Basic " + t, "Content-Type": "application/json; charset=utf-8"}

def charger_etat():
    return json.load(open(ETAT, encoding="utf-8")) if os.path.exists(ETAT) else {}

def sauver_etat(e):
    json.dump(e, open(ETAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def contenu_html(page):
    """Le corps de la page : les sections dans l'ordre, telles quelles.
    Le thème enfant porte le CSS — on ne réécrit pas le balisage."""
    return "\n".join(s["html"] for s in page["sections"])

def meta_seo(page):
    """Titre et résumé posés pour Rank Math ET Yoast : celle qui est installée les lit,
    l'autre ignore les clés qui ne la concernent pas."""
    return {
        "rank_math_title":       page["seo"]["title"],
        "rank_math_description": page["seo"]["description"],
        "_yoast_wpseo_title":    page["seo"]["title"],
        "_yoast_wpseo_metadesc": page["seo"]["description"],
    }

def trouver_par_slug(slug, headers):
    r = requests.get(f"{API}/pages", params={"slug": slug, "status": "any", "per_page": 5},
                     headers=headers, timeout=30)
    r.raise_for_status()
    d = r.json()
    return d[0]["id"] if d else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="", help="accueil | hub | prestation | commune | support")
    ap.add_argument("--redirections", action="store_true")
    ap.add_argument("--fichier", default="contenu-wordpress.json")
    a = ap.parse_args()

    d = json.load(open(a.fichier, encoding="utf-8"))
    pages = d["pages"]
    if a.only:
        pages = [p for p in pages if p["gabarit"] == a.only]

    if a.redirections:
        print("source;cible;code")
        for p in d["pages"]:
            src = p["ancienne_url"].replace(d["site"]["url"], "")
            par = p.get("parent")
            cible = "/" if p["slug"] == "accueil" else f"/{par + '/' if par else ''}{p['slug']}/"
            if src != cible:
                print(f"{src};{cible};301")
        # les deux pages fusionnées de l'audit du 15/08/2026
        print("/pages/installateur-rge.html;/certifications-rge/;301")
        print("/pages/qui-sommes-nous.html;/artisan-chauffagiste/;301")
        return

    if not a.dry_run and not all([WP, USER, PWD]):
        sys.exit("WP_URL, WP_USER et WP_APP_PASSWORD sont obligatoires (voir l'en-tête du script).")

    h = auth() if not a.dry_run else {}
    etat = charger_etat()

    # ── passe 1 : les pages sans parent, pour que les IDs existent avant les enfants
    ordre = sorted(pages, key=lambda p: (p["parent"] is not None, p["menu_ordre"], p["slug"]))
    cree = maj = 0
    for p in ordre:
        corps = {
            "title":   p["titre"],
            "slug":    p["slug"],
            "status":  p["statut"],
            "content": contenu_html(p),
            "menu_order": p["menu_ordre"],
            "meta":    meta_seo(p),
        }
        if p["parent"]:
            pid = etat.get(p["parent"])
            if pid and pid > 0: corps["parent"] = pid
            elif pid == -1: corps["parent"] = "(simulation)"
            else:   print(f"  ⚠ parent « {p['parent']} » inconnu pour {p['slug']} — page créée à la racine")

        if a.dry_run:
            print(f"[simulation] {p['gabarit']:11} {p['slug']:42} "
                  f"{len(corps['content']):6d} car.  parent={p['parent'] or '—'}")
            etat[p["slug"]] = -1
            continue

        existant = (etat.get(p["slug"]) or 0) or trouver_par_slug(p["slug"], h)
        if existant:
            r = requests.post(f"{API}/pages/{existant}", headers=h,
                              data=json.dumps(corps, ensure_ascii=False).encode(), timeout=60)
            action = "mise à jour"; maj += 1
        else:
            r = requests.post(f"{API}/pages", headers=h,
                              data=json.dumps(corps, ensure_ascii=False).encode(), timeout=60)
            action = "créée"; cree += 1
        if r.status_code >= 300:
            print(f"  ✗ {p['slug']} — HTTP {r.status_code} : {r.text[:200]}")
            continue
        etat[p["slug"]] = r.json()["id"]
        sauver_etat(etat)
        print(f"  ✓ {p['slug']:42} {action} (ID {etat[p['slug']]})")
        time.sleep(0.25)

    if a.dry_run:
        print(f"\n{len(ordre)} pages simulées. Aucun appel d'écriture n'a été fait.")
    else:
        print(f"\n{cree} créées · {maj} mises à jour · état dans {ETAT}")

if __name__ == "__main__":
    main()
