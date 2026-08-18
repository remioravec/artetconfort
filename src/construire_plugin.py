#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Construit l'extension WordPress « Art et Confort ».

Le site est aujourd'hui un WordPress vide. Cette extension y pose le site
entier : les 42 pages avec leur hiérarchie, le balisage, les données
structurées, la charte graphique, le menu, les 43 redirections et le plan du
site. Elle s'installe depuis wp-admin, sans toucher un fichier sur le serveur.

    python3 src/construire_plugin.py

Produit :
    wordpress-plugin/art-et-confort/     l'extension, lisible fichier par fichier
    wordpress-plugin/art-et-confort.zip  le paquet à téléverser dans wp-admin

Le rendu reprend exactement celui de src/build.py : même en-tête, même pied de
page, même fil d'Ariane, mêmes données structurées. Les deux sortent de la même
source, src/contenu.json.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402  (le générateur du site statique, réutilisé tel quel)

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "wordpress-plugin"
PLUGIN = SORTIE / "art-et-confort"

VERSION = "1.6.0"

# Dans WordPress, les fichiers ne sont plus servis depuis la racine du site mais
# depuis le répertoire de l'extension. On remplace donc les chemins par un jeton
# que PHP échange à l'affichage contre l'adresse réelle de l'extension.
JETON = "%%AEC_ASSETS%%"


# --------------------------------------------------------------------------- #

def vers_jeton(html: str) -> str:
    """Remplace les chemins du site statique par le jeton d'adresse."""
    for prefixe in ("/images/", "/css/", "/js/"):
        html = html.replace(build.DOMAINE + prefixe, JETON + prefixe)
        html = html.replace(f'"{prefixe}', f'"{JETON}{prefixe}')
        html = html.replace(f"'{prefixe}", f"'{JETON}{prefixe}")
        html = html.replace(f"({prefixe}", f"({JETON}{prefixe}")
    return html


def donnees_des_pages():
    site, pages, par_slug = build.charger()
    table = build.table_de_reecriture(pages)

    entete = vers_jeton(build.entete(pages, par_slug))
    pied = vers_jeton(build.pied(pages, par_slug))

    sortie = []
    for page in pages:
        fil = build.fil_dariane(page, par_slug)
        jsonld = build.donnees_structurees(page, site, fil, table)
        jsonld = re.search(r"<script[^>]*>(.*?)</script>", jsonld, re.S).group(1).strip()

        sortie.append({
            "slug": page["slug"],
            "parent": page.get("parent") or "",
            "gabarit": page["gabarit"],
            "url": page["url"],
            "titre": build.nom_court(page),
            "titre_complet": page["titre"],
            "seo_titre": page["seo"]["title"],
            "seo_resume": page["seo"]["description"],
            "canonique": build.DOMAINE + page["url"],
            "image_sociale": vers_jeton(build.image_sociale(page)),
            "fil": fil,
            "jsonld": vers_jeton(jsonld),
            "contenu": vers_jeton(build.corps(page, table, par_slug["contact"]["url"])),
        })

    return site, sortie, entete, pied, vers_jeton(build.corps_404(par_slug))


# --------------------------------------------------------------------------- #
# Les fichiers PHP
# --------------------------------------------------------------------------- #

PRINCIPAL = '''<?php
/**
 * Plugin Name:       Art et Confort — le site
 * Plugin URI:        https://art-et-confort.com
 * Description:       Pose le site complet d'Art et Confort : les 42 pages et leur hiérarchie, le balisage pour Google, les données structurées, la charte graphique, le menu, les 43 redirections de l'ancienne structure et le plan du site. Tout est créé à l'activation ; rien n'est écrit sur le serveur à la main.
 * Version:           {version}
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Author:            Rémi Oravec
 * License:           GPL-2.0-or-later
 * Text Domain:       art-et-confort
 */

if (!defined('ABSPATH')) {{
    exit;
}}

define('AEC_VERSION', '{version}');
define('AEC_FICHIER', __FILE__);
define('AEC_CHEMIN', plugin_dir_path(__FILE__));
define('AEC_URL', plugin_dir_url(__FILE__));
define('AEC_ASSETS', rtrim(plugin_dir_url(__FILE__), '/') . '/assets');

/** La marque qui dit « cette page appartient au site, elle se rend avec notre gabarit ». */
define('AEC_MARQUE', '_aec_page');

require_once AEC_CHEMIN . 'inc/donnees.php';
require_once AEC_CHEMIN . 'inc/installation.php';
require_once AEC_CHEMIN . 'inc/rendu.php';
require_once AEC_CHEMIN . 'inc/redirections.php';
require_once AEC_CHEMIN . 'inc/plan-du-site.php';
require_once AEC_CHEMIN . 'inc/admin.php';

register_activation_hook(__FILE__, 'aec_activer');
register_deactivation_hook(__FILE__, 'aec_desactiver');
'''

DONNEES = '''<?php
/**
 * Lecture de la source : data/pages.json porte les 42 pages, data/chassis.json
 * l'en-tête et le pied de page, data/redirections.json les 43 redirections.
 *
 * Ces fichiers sont lus à l'activation, et seulement là : ensuite tout vit dans
 * la base de données WordPress, où le client peut modifier les pages.
 */

if (!defined('ABSPATH')) {
    exit;
}

function aec_lire_json($nom)
{
    $chemin = AEC_CHEMIN . 'data/' . $nom . '.json';
    if (!file_exists($chemin)) {
        return [];
    }
    $donnees = json_decode(file_get_contents($chemin), true);
    return is_array($donnees) ? $donnees : [];
}

/** Remplace le jeton par l'adresse réelle des fichiers de l'extension. */
function aec_adresses($html)
{
    return str_replace('%%AEC_ASSETS%%', AEC_ASSETS, (string) $html);
}
'''

INSTALLATION = '''<?php
/**
 * Ce qui se passe à l'activation.
 *
 * Trois choses, dans cet ordre : les permaliens (sans quoi les URLs propres ne
 * répondent pas), les 42 pages avec leur hiérarchie, puis la page d'accueil.
 *
 * L'opération est reprenable : relancée, elle met à jour les pages existantes
 * au lieu d'en créer de nouvelles. Le repère est le couple slug + parent.
 */

if (!defined('ABSPATH')) {
    exit;
}

function aec_activer()
{
    aec_regler_permaliens();
    $identifiants = aec_poser_les_pages();
    aec_regler_page_daccueil($identifiants);
    aec_regler_langue();
    aec_ranger_contenu_par_defaut();
    aec_https_partout();

    update_option('aec_version', AEC_VERSION);
    update_option('aec_pages', $identifiants);

    aec_regle_du_plan();
    flush_rewrite_rules();
    update_option('aec_regles', AEC_VERSION);

    aec_vider_le_cache();
}

/**
 * Le cache doit tomber, sinon rien de ce qui précède ne se voit.
 *
 * LiteSpeed Cache est actif sur cet hébergement et sert des copies de plusieurs
 * heures. Sans purge, on active l'extension et le site continue d'afficher la
 * page d'avant — on croit que rien ne s'est passé.
 */
function aec_vider_le_cache()
{
    do_action('litespeed_purge_all');       // LiteSpeed Cache
    if (function_exists('wp_cache_flush')) {
        wp_cache_flush();                   // cache d'objets
    }
    if (function_exists('opcache_reset')) {
        @opcache_reset();
    }
}

function aec_desactiver()
{
    // Les pages restent : désactiver l'extension ne doit jamais effacer le site.
    // Seules les règles d'URL sont relâchées.
    delete_option('aec_regles');
    flush_rewrite_rules();
}

/**
 * Sans permaliens en « titre de la publication », /entretien/contrat-entretien-chaudiere/
 * ne répond pas : WordPress sert ?page_id=42 et toute la structure d'URL tombe.
 */
function aec_regler_permaliens()
{
    if (get_option('permalink_structure') !== '/%postname%/') {
        update_option('permalink_structure', '/%postname%/');
    }
}

function aec_regler_langue()
{
    if (!get_option('blogname') || get_option('blogname') === 'art-et-confort.com') {
        update_option('blogname', 'Art et Confort');
    }
    if (!get_option('blogdescription')) {
        update_option('blogdescription', 'Plombier chauffagiste à Lens et Béthune');
    }
}

/**
 * Crée ou met à jour les 42 pages. Les parents d'abord : une page fille a besoin
 * de l'identifiant de sa mère pour se ranger dessous.
 */
function aec_poser_les_pages()
{
    $pages = aec_lire_json('pages');
    $identifiants = [];

    // Les pages sans parent, puis les autres : deux passes suffisent, l'arbre
    // du site n'a que deux étages sous l'accueil.
    foreach ([true, false] as $racines) {
        foreach ($pages as $page) {
            $est_racine = empty($page['parent']);
            if ($est_racine !== $racines) {
                continue;
            }
            $parent = 0;
            if (!$est_racine) {
                if (empty($identifiants[$page['parent']])) {
                    continue;   // parent absent : on ne crée pas d'orpheline
                }
                $parent = $identifiants[$page['parent']];
            }
            $identifiants[$page['slug']] = aec_poser_une_page($page, $parent);
        }
    }

    return $identifiants;
}

function aec_poser_une_page($page, $parent)
{
    $existante = aec_trouver_page($page['slug'], $parent);

    $donnees = [
        'post_type'      => 'page',
        'post_name'      => $page['slug'],
        'post_title'     => $page['titre_complet'],
        'post_content'   => $page['contenu'],
        'post_status'    => 'publish',
        'post_parent'    => $parent,
        'post_author'    => aec_auteur(),
        'comment_status' => 'closed',
        'ping_status'    => 'closed',
    ];

    if ($existante) {
        $donnees['ID'] = $existante;
        $id = wp_update_post($donnees, true);
    } else {
        $id = wp_insert_post($donnees, true);
    }

    if (is_wp_error($id)) {
        return 0;
    }

    // Le balisage de la page. Rangé en méta : c'est ce que inc/rendu.php relit
    // à chaque affichage pour écrire le <head>.
    update_post_meta($id, AEC_MARQUE, '1');
    update_post_meta($id, '_aec_gabarit', $page['gabarit']);
    update_post_meta($id, '_aec_titre_seo', $page['seo_titre']);
    update_post_meta($id, '_aec_resume', $page['seo_resume']);
    update_post_meta($id, '_aec_canonique', $page['canonique']);
    update_post_meta($id, '_aec_image_sociale', $page['image_sociale']);
    update_post_meta($id, '_aec_jsonld', $page['jsonld']);
    // JSON_UNESCAPED_UNICODE n'est pas un détail de forme : sans lui, « Dépannage »
    // est encodé \u00e9, et update_post_meta retire l'antislash au passage — il
    // ne reste que « Du00e9pannage » dans le fil d'Ariane. Sans antislash dans la
    // chaîne, il n'y a plus rien à retirer.
    update_post_meta($id, '_aec_fil',
        wp_json_encode($page['fil'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));

    // Les mêmes champs sous les noms que lisent Rank Math et Yoast : si l'une
    // de ces extensions est installée un jour, le balisage est déjà en place.
    update_post_meta($id, 'rank_math_title', $page['seo_titre']);
    update_post_meta($id, 'rank_math_description', $page['seo_resume']);
    update_post_meta($id, '_yoast_wpseo_title', $page['seo_titre']);
    update_post_meta($id, '_yoast_wpseo_metadesc', $page['seo_resume']);

    return (int) $id;
}

/** Retrouve la page par son slug sous le bon parent, y compris à la corbeille. */
function aec_trouver_page($slug, $parent)
{
    $trouvees = get_posts([
        'post_type'        => 'page',
        'name'             => $slug,
        'post_parent'      => $parent,
        'post_status'      => ['publish', 'draft', 'pending', 'private', 'trash'],
        'numberposts'      => 1,
        'suppress_filters' => false,
    ]);

    return $trouvees ? (int) $trouvees[0]->ID : 0;
}

function aec_auteur()
{
    $utilisateur = get_current_user_id();
    if ($utilisateur) {
        return $utilisateur;
    }
    $administrateurs = get_users(['role' => 'administrator', 'number' => 1, 'fields' => 'ID']);
    return $administrateurs ? (int) $administrateurs[0] : 1;
}

/**
 * WordPress arrive avec trois meubles de démonstration : une « Page d'exemple »,
 * un article « Bonjour tout le monde ! » et son commentaire. Laissés en ligne,
 * ils s'indexent et s'affichent avec le thème nu — c'est exactement ce qui donne
 * l'impression de tomber sur un WordPress vide au lieu du site.
 *
 * On les met à la corbeille, et seulement si personne n'y a touché : un contenu
 * réécrit par le client n'est plus un contenu de démonstration.
 */
function aec_ranger_contenu_par_defaut()
{
    aec_ranger_si_intact(get_page_by_path('page-d-exemple') ?: get_page_by_path('sample-page'),
                         ['exemple', 'sample']);

    // Le slug de l'article de démonstration dépend de la langue d'installation :
    // « hello-world » en anglais, « bonjour-tout-le-monde » en français. On
    // regarde les deux, et à défaut le tout premier article, que WordPress crée
    // toujours avec l'identifiant 1.
    $candidats = [];
    foreach (['hello-world', 'bonjour-tout-le-monde'] as $slug) {
        $candidats = array_merge($candidats, get_posts([
            'post_type' => 'post', 'name' => $slug,
            'post_status' => 'publish', 'numberposts' => 1,
        ]));
    }
    $premier = get_post(1);
    if ($premier && $premier->post_type === 'post') {
        $candidats[] = $premier;
    }
    foreach ($candidats as $article) {
        aec_ranger_si_intact($article,
                             ['Bonjour tout le monde', 'Hello world',
                              'Bienvenue dans WordPress', 'Welcome to WordPress']);
    }

    // Le commentaire de démonstration, qui accompagne l'article.
    foreach (get_comments(['number' => 5, 'status' => 'approve']) as $commentaire) {
        if (strpos($commentaire->comment_author_url, 'wordpress.org') !== false) {
            wp_trash_comment($commentaire->comment_ID);
        }
    }
}

function aec_ranger_si_intact($contenu, array $indices)
{
    if (!$contenu || $contenu->post_status !== 'publish') {
        return;
    }
    foreach ($indices as $indice) {
        if (stripos($contenu->post_content, $indice) !== false
            || stripos($contenu->post_title, $indice) !== false) {
            wp_trash_post($contenu->ID);
            return;
        }
    }
}

/**
 * L'adresse du site était enregistrée en http alors que la page d'accueil est
 * servie en https : les deux réglages doivent dire la même chose, sans quoi
 * WordPress fabrique des liens en http que le serveur redirige ensuite.
 */
function aec_https_partout()
{
    $accueil = get_option('home');
    if (strpos($accueil, 'https://') !== 0) {
        return;
    }
    if (strpos((string) get_option('siteurl'), 'http://') === 0) {
        update_option('siteurl', str_replace('http://', 'https://', get_option('siteurl')));
    }
}

/** L'accueil du site est la page « accueil », pas la liste des articles. */
function aec_regler_page_daccueil($identifiants)
{
    if (empty($identifiants['accueil'])) {
        return;
    }
    update_option('show_on_front', 'page');
    update_option('page_on_front', $identifiants['accueil']);
}
'''

RENDU = '''<?php
/**
 * L'affichage.
 *
 * Une page du site se rend avec son propre gabarit, pas avec celui du thème :
 * c'est ce qui garantit qu'elle sort à l'écran exactement comme elle a été
 * conçue et contrôlée. Le thème reste en place pour tout le reste du site.
 *
 * wp_head() et wp_footer() sont appelés : les autres extensions (cache,
 * statistiques) continuent de fonctionner normalement.
 */

if (!defined('ABSPATH')) {
    exit;
}

/** Cette page nous appartient-elle ? */
function aec_est_notre_page($post = null)
{
    $post = $post ?: get_post();
    return $post && get_post_meta($post->ID, AEC_MARQUE, true) === '1';
}

/** Le gabarit pleine page prend la main. */
add_filter('template_include', function ($gabarit) {
    if (is_singular('page') && aec_est_notre_page()) {
        return AEC_CHEMIN . 'templates/page.php';
    }
    if (is_404()) {
        return AEC_CHEMIN . 'templates/404.php';
    }
    return $gabarit;
}, 99);

/** La charte graphique du site. */
/** Nos pages, plus la page « introuvable », qui porte le même habillage. */
function aec_page_a_habiller()
{
    return is_404() || (is_singular('page') && aec_est_notre_page());
}

add_action('wp_enqueue_scripts', function () {
    if (!aec_page_a_habiller()) {
        return;
    }

    wp_enqueue_style('aec-inter',
        'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap',
        [], null);
    wp_enqueue_style('aec-icones',
        'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css',
        [], null);
    wp_enqueue_style('aec-site', AEC_ASSETS . '/css/style.css', [], AEC_VERSION);
    wp_enqueue_style('aec-gabarits', AEC_ASSETS . '/css/gabarits.css', ['aec-site'], AEC_VERSION);

    wp_enqueue_script('aec-principal', AEC_ASSETS . '/js/main.js', [], AEC_VERSION, true);
    wp_enqueue_script('aec-mesure', AEC_ASSETS . '/js/mesure.js', [], AEC_VERSION, true);

    // Les styles du thème par blocs se superposeraient à la charte du site et
    // en changeraient l'allure. Sur nos pages seulement, on les met de côté.
    wp_dequeue_style('global-styles');
    wp_dequeue_style('wp-block-library');
    wp_dequeue_style('wp-block-library-theme');
    wp_dequeue_style('classic-theme-styles');
    wp_dequeue_style('twentytwentyfive-style');
}, 100);

/** Le titre affiché dans l'onglet et dans les résultats Google. */
add_filter('pre_get_document_title', function ($titre) {
    if (is_404()) {
        return 'Page introuvable — Art et Confort';
    }
    if (is_singular('page') && aec_est_notre_page()) {
        $notre = get_post_meta(get_the_ID(), '_aec_titre_seo', true);
        if ($notre) {
            return $notre;
        }
    }
    return $titre;
}, 99);

/**
 * Le <head> : résumé Google, balise canonique, aperçu sur les réseaux, données
 * structurées. WordPress n'en pose aucun tout seul, et aucune extension de
 * référencement n'est installée : c'est ici que tout se joue.
 */
add_action('wp_head', function () {
    if (is_404()) {
        // Une page d'erreur n'a ni résumé ni canonique : seulement de quoi
        // s'afficher correctement.
        printf('<link rel="icon" href="%1$s/images/favicon.ico" sizes="any">' . "\n"
             . '<link rel="apple-touch-icon" sizes="180x180" href="%1$s/images/apple-touch-icon.png">' . "\n"
             . '<meta name="theme-color" content="#0490ac">' . "\n", AEC_ASSETS);
        return;
    }
    if (!is_singular('page') || !aec_est_notre_page()) {
        return;
    }

    $id = get_the_ID();
    $resume     = get_post_meta($id, '_aec_resume', true);
    $canonique  = get_post_meta($id, '_aec_canonique', true);
    $titre      = get_post_meta($id, '_aec_titre_seo', true);
    $image      = aec_adresses(get_post_meta($id, '_aec_image_sociale', true));
    $jsonld     = aec_adresses(get_post_meta($id, '_aec_jsonld', true));

    $lignes = [
        sprintf('<meta name="description" content="%s">', esc_attr($resume)),
        sprintf('<link rel="canonical" href="%s">', esc_url($canonique)),
        '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">',
        '<meta name="author" content="Art et Confort - François Watrelot">',
        '<meta name="geo.region" content="FR-62">',
        '<meta name="geo.placename" content="Auchy-les-Mines">',
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="fr_FR">',
        '<meta property="og:site_name" content="Art et Confort">',
        sprintf('<meta property="og:title" content="%s">', esc_attr($titre)),
        sprintf('<meta property="og:description" content="%s">', esc_attr($resume)),
        sprintf('<meta property="og:url" content="%s">', esc_url($canonique)),
        sprintf('<meta property="og:image" content="%s">', esc_url($image)),
        '<meta name="twitter:card" content="summary_large_image">',
        sprintf('<meta name="twitter:title" content="%s">', esc_attr($titre)),
        sprintf('<meta name="twitter:description" content="%s">', esc_attr($resume)),
        sprintf('<meta name="twitter:image" content="%s">', esc_url($image)),
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        sprintf('<link rel="icon" href="%s/images/favicon.ico" sizes="any">', AEC_ASSETS),
        sprintf('<link rel="icon" type="image/png" sizes="32x32" href="%s/images/favicon-32.png">', AEC_ASSETS),
        sprintf('<link rel="icon" type="image/png" sizes="16x16" href="%s/images/favicon-16.png">', AEC_ASSETS),
        sprintf('<link rel="apple-touch-icon" sizes="180x180" href="%s/images/apple-touch-icon.png">', AEC_ASSETS),
        sprintf('<link rel="manifest" href="%s">', esc_url(home_url('/site.webmanifest'))),
        '<meta name="theme-color" content="#0490ac">',
    ];

    echo "\\n" . implode("\\n", $lignes) . "\\n";

    if ($jsonld) {
        echo '<script type="application/ld+json">' . "\\n" . $jsonld . "\\n" . '</script>' . "\\n";
    }
}, 1);

/** WordPress ajoute sa propre canonique : elle ferait doublon avec la nôtre. */
add_action('template_redirect', function () {
    if (is_singular('page') && aec_est_notre_page()) {
        remove_action('wp_head', 'rel_canonical');
    }
});

/** Le contenu est du HTML complet : wpautop y ajouterait des paragraphes parasites. */
add_filter('the_content', function ($contenu) {
    if (is_singular('page') && aec_est_notre_page()) {
        return aec_adresses($contenu);
    }
    return $contenu;
}, 5);

add_action('wp', function () {
    if (is_singular('page') && aec_est_notre_page()) {
        remove_filter('the_content', 'wpautop');
        remove_filter('the_content', 'wptexturize');
    }
});

/** L'en-tête et le pied de page du site. */
function aec_chassis($quoi)
{
    static $chassis = null;
    if ($chassis === null) {
        $chassis = aec_lire_json('chassis');
    }
    return aec_adresses($chassis[$quoi] ?? '');
}

/** Le fil d'Ariane affiché. */
function aec_fil_dariane()
{
    $fil = json_decode((string) get_post_meta(get_the_ID(), '_aec_fil', true), true);
    if (!is_array($fil) || count($fil) < 2) {
        return '';
    }

    $elements = [];
    $dernier = count($fil) - 1;
    foreach ($fil as $rang => $etape) {
        if ($rang === $dernier) {
            $elements[] = sprintf('<li aria-current="page">%s</li>', esc_html($etape['nom']));
        } else {
            $elements[] = sprintf('<li><a href="%s">%s</a></li>',
                esc_url(home_url($etape['url'])), esc_html($etape['nom']));
        }
    }

    return '<nav class="fil-ariane" aria-label="Fil d\\'Ariane"><div class="container"><ol>'
        . implode('', $elements) . '</ol></div></nav>';
}
'''

REDIRECTIONS = '''<?php
/**
 * Les 43 redirections de l'ancienne structure.
 *
 * L'ancien site rangeait ses pages sous /pages/entretien.html. Ces adresses sont
 * encore connues de Google et des gens qui les ont mises en favori. Sans
 * redirection, elles tombent en 404 et la visite est perdue — avec elle, la
 * réputation accumulée par la page.
 *
 * Une extension de redirections ferait le même travail ; celle-ci évite de la
 * poser et se met à jour avec le site.
 */

if (!defined('ABSPATH')) {
    exit;
}

add_action('template_redirect', function () {
    if (is_admin() || !is_404()) {
        return;
    }

    $demande = strtok($_SERVER['REQUEST_URI'] ?? '', '?');
    $demande = '/' . ltrim((string) $demande, '/');

    static $table = null;
    if ($table === null) {
        $table = aec_lire_json('redirections');
    }

    if (!empty($table[$demande])) {
        wp_redirect(home_url($table[$demande]), 301);
        exit;
    }

    // Tout ce qui traîne encore sous /pages/ remonte à l'accueil plutôt que de
    // finir en 404 : mieux vaut une page d'accueil qu'une impasse.
    if (strpos($demande, '/pages/') === 0) {
        wp_redirect(home_url('/'), 301);
        exit;
    }
}, 1);

/**
 * Les archives que WordPress ouvre d'office, et que ce site n'utilise pas.
 *
 * /author/… expose l'adresse e-mail de l'artisan dans l'URL. /2026/ liste les
 * publications par date. Toutes deux répondent en 200, s'indexent, et
 * s'affichent avec le thème nu : on croit être tombé sur un WordPress vide au
 * lieu du site. Le site n'a pas de blog aujourd'hui — ces adresses ne mènent
 * nulle part d'utile.
 *
 * Elles remontent donc à l'accueil. Le jour où l'artisan publie de vrais
 * articles, ses articles gardent leur propre adresse : seules les archives
 * automatiques sont fermées.
 */
add_action('template_redirect', function () {
    if (is_admin() || is_feed() || is_robots()) {
        return;
    }
    if (is_author() || is_date()) {
        wp_redirect(home_url('/'), 301);
        exit;
    }
}, 1);

/** Ceinture et bretelles : si une de ces adresses réapparaît, elle ne s'indexe pas. */
add_filter('wp_robots', function ($robots) {
    if (is_author() || is_date() || is_search() || is_404()) {
        $robots['noindex'] = true;
        $robots['follow'] = true;
    }
    return $robots;
});

/** L'auteur n'a pas à figurer dans les adresses : plus de lien vers son archive. */
add_filter('author_link', function () {
    return home_url('/');
});
'''

PLAN = '''<?php
/**
 * Le plan du site, à /sitemap.xml.
 *
 * C'est l'adresse déjà déclarée dans la Search Console et dans robots.txt. Le
 * plan natif de WordPress vit à /wp-sitemap.xml et mêle les articles, les
 * catégories et les auteurs : il n'aide pas ici. On sert le nôtre, qui ne
 * contient que les 42 pages, chacune avec sa priorité.
 */

if (!defined('ABSPATH')) {
    exit;
}

/**
 * La règle qui fait répondre /sitemap.xml.
 *
 * Elle est posée en deux endroits, et ce n'est pas un oubli : à l'activation,
 * parce que le vidage des règles qui suit doit déjà la connaître, et sur init,
 * parce que WordPress reconstruit ses règles à chaque enregistrement des
 * permaliens. Déclarée à un seul des deux endroits, elle disparaît un jour.
 */
function aec_regle_du_plan()
{
    add_rewrite_rule('^sitemap\\.xml$', 'index.php?aec_plan=1', 'top');
}
add_action('init', 'aec_regle_du_plan');

add_filter('query_vars', function ($vars) {
    $vars[] = 'aec_plan';
    return $vars;
});

/**
 * Filet de sécurité : si les règles en base ne connaissent pas encore notre
 * plan du site, on les reconstruit une fois. Sans quoi /sitemap.xml renverrait
 * vers le plan natif de WordPress, qui mêle articles, catégories et auteurs.
 */
add_action('init', function () {
    if (get_option('aec_regles') === AEC_VERSION) {
        return;
    }
    $regles = get_option('rewrite_rules');
    if (is_array($regles) && isset($regles['^sitemap\\.xml$'])) {
        update_option('aec_regles', AEC_VERSION);
        return;
    }
    flush_rewrite_rules();
    update_option('aec_regles', AEC_VERSION);
}, 99);

/**
 * Sans cela, WordPress ajoute une barre finale : /sitemap.xml renverrait en 301
 * vers /sitemap.xml/. Le plan finit par s'afficher, mais après un détour que la
 * Search Console n'a pas à faire.
 */
add_filter('redirect_canonical', function ($nouvelle, $ancienne) {
    return get_query_var('aec_plan') ? false : $nouvelle;
}, 10, 2);

add_action('template_redirect', function () {
    if (!get_query_var('aec_plan')) {
        return;
    }

    $priorites = [
        'accueil' => '1.0', 'hub' => '0.9', 'prestation' => '0.8',
        'commune' => '0.7', 'support' => '0.5',
    ];

    $pages = get_posts([
        'post_type'   => 'page',
        'post_status' => 'publish',
        'numberposts' => -1,
        'meta_key'    => AEC_MARQUE,
        'meta_value'  => '1',
    ]);

    // Les pages qui rapportent en tête : l'accueil, puis les hubs, puis les
    // prestations. À priorité égale, l'ordre alphabétique, pour que deux plans
    // engendrés à un jour d'écart restent comparables.
    $lignes = [];
    foreach ($pages as $page) {
        $gabarit = get_post_meta($page->ID, '_aec_gabarit', true);
        $lignes[] = [
            'url'        => get_permalink($page),
            'modifiee'   => get_post_modified_time('Y-m-d', true, $page),
            'frequence'  => in_array($gabarit, ['accueil', 'hub'], true) ? 'weekly' : 'monthly',
            'priorite'   => $priorites[$gabarit] ?? '0.5',
        ];
    }
    usort($lignes, function ($a, $b) {
        return [$b['priorite'], $a['url']] <=> [$a['priorite'], $b['url']];
    });

    header('Content-Type: application/xml; charset=UTF-8');
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\\n";
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\\n";

    foreach ($lignes as $ligne) {
        printf(
            "  <url>\\n    <loc>%s</loc>\\n    <lastmod>%s</lastmod>\\n"
            . "    <changefreq>%s</changefreq>\\n    <priority>%s</priority>\\n  </url>\\n",
            esc_url($ligne['url']), esc_html($ligne['modifiee']),
            esc_html($ligne['frequence']), esc_html($ligne['priorite'])
        );
    }

    echo '</urlset>';
    exit;
});

/** Le plan natif de WordPress ferait doublon avec le nôtre. */
add_filter('wp_sitemaps_enabled', '__return_false');

/**
 * L'icône d'onglet et le manifeste, servis à la racine du domaine.
 *
 * Les balises <link> du <head> suffisent aux navigateurs récents, mais deux
 * requêtes partent quand même vers la racine, sans lire la page :
 * /favicon.ico, demandé d'office par tous les navigateurs, et
 * /site.webmanifest, que réclament les téléphones. Sans ces deux réponses, le
 * site renvoie une 404 à chaque visite — invisible pour l'internaute, mais
 * bien réelle dans les journaux et dans les outils de mesure.
 */
add_action('template_redirect', function () {
    $demande = strtok($_SERVER['REQUEST_URI'] ?? '', '?');
    $demande = '/' . ltrim((string) $demande, '/');

    if ($demande === '/favicon.ico') {
        aec_servir(AEC_CHEMIN . 'assets/images/favicon.ico', 'image/x-icon');
    }

    if ($demande === '/site.webmanifest') {
        // Écrit ici plutôt que servi depuis un fichier : les icônes vivent dans
        // le répertoire de l'extension, dont l'adresse n'est connue qu'à
        // l'exécution.
        // WordPress a déjà classé la demande en 404 : on rétablit le 200, sans
        // quoi le manifeste serait servi avec un code d'erreur.
        status_header(200);
        nocache_headers_remove();
        header('Content-Type: application/manifest+json; charset=UTF-8');
        header('Cache-Control: public, max-age=604800');
        echo wp_json_encode([
            'name'             => 'Art et Confort — plombier chauffagiste',
            'short_name'       => 'Art et Confort',
            'description'      => 'Plombier chauffagiste certifié RGE à Lens et Béthune.',
            'start_url'        => home_url('/'),
            'display'          => 'browser',
            'background_color' => '#ffffff',
            'theme_color'      => '#0490ac',
            'lang'             => 'fr-FR',
            'icons'            => [
                ['src' => AEC_ASSETS . '/images/icone-192.png',
                 'sizes' => '192x192', 'type' => 'image/png'],
                ['src' => AEC_ASSETS . '/images/icone-512.png',
                 'sizes' => '512x512', 'type' => 'image/png', 'purpose' => 'any maskable'],
            ],
        ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        exit;
    }
}, 0);

/** WordPress pose des en-têtes « ne pas mettre en cache » sur ses 404. */
function nocache_headers_remove()
{
    header_remove('Expires');
    header_remove('Cache-Control');
    header_remove('Pragma');
}

function aec_servir($chemin, $type)
{
    if (!file_exists($chemin)) {
        return;
    }
    status_header(200);
    nocache_headers_remove();
    header('Content-Type: ' . $type);
    header('Content-Length: ' . filesize($chemin));
    header('Cache-Control: public, max-age=604800');
    readfile($chemin);
    exit;
}

/** robots.txt annonce le bon plan. */
add_filter('robots_txt', function ($sortie) {
    $sortie = "User-agent: *\\nAllow: /\\nDisallow: /wp-admin/\\nAllow: /wp-admin/admin-ajax.php\\n\\n";
    $sortie .= 'Sitemap: ' . home_url('/sitemap.xml') . "\\n";
    return $sortie;
}, 20);
'''

ADMIN = '''<?php
/**
 * Ce que le client voit dans son tableau de bord : un écran, une phrase par
 * chose faite, et un bouton pour reposer les pages si besoin.
 */

if (!defined('ABSPATH')) {
    exit;
}

add_action('admin_menu', function () {
    add_menu_page(
        'Art et Confort', 'Art et Confort', 'manage_options',
        'art-et-confort', 'aec_ecran_admin', 'dashicons-admin-home', 3
    );
});

add_action('admin_post_aec_reposer', function () {
    if (!current_user_can('manage_options') || !check_admin_referer('aec_reposer')) {
        wp_die('Action non autorisée.');
    }
    aec_activer();
    wp_redirect(admin_url('admin.php?page=art-et-confort&repose=1'));
    exit;
});

function aec_ecran_admin()
{
    $pages = get_posts([
        'post_type' => 'page', 'post_status' => 'publish', 'numberposts' => -1,
        'meta_key' => AEC_MARQUE, 'meta_value' => '1', 'fields' => 'ids',
    ]);

    echo '<div class="wrap">';
    echo '<h1>Art et Confort — le site</h1>';

    if (isset($_GET['repose'])) {
        echo '<div class="notice notice-success"><p>Les pages ont été reposées.</p></div>';
    }

    printf('<p><strong>%d pages</strong> en ligne, sur les 42 attendues.</p>', count($pages));

    echo '<h2>Ce que l\\'extension tient à jour</h2><ul style="list-style:disc;margin-left:1.5em">';
    foreach ([
        'Les 42 pages et leur hiérarchie : /entretien/contrat-entretien-chaudiere/',
        'Le titre et le résumé affichés par Google, page par page',
        'La balise canonique, le fil d\\'Ariane balisé et les données structurées',
        'Les 43 redirections de l\\'ancienne structure /pages/x.html',
        'Le plan du site, à /sitemap.xml',
        'La charte graphique et le menu',
    ] as $ligne) {
        echo '<li>' . $ligne . '</li>';
    }
    echo '</ul>';

    echo '<h2>Reposer les pages</h2>';
    echo '<p>À utiliser après une mise à jour de l\\'extension, ou si une page a été '
       . 'supprimée par erreur. Les pages existantes sont mises à jour, pas dupliquées. '
       . '<strong>Les modifications faites à la main dans l\\'éditeur seront écrasées.</strong></p>';
    echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
    wp_nonce_field('aec_reposer');
    echo '<input type="hidden" name="action" value="aec_reposer">';
    submit_button('Reposer les 42 pages', 'secondary');
    echo '</form>';

    echo '<h2>À faire une fois</h2><ol style="list-style:decimal;margin-left:1.5em">';
    echo '<li>Réglages → Permaliens : vérifier « Titre de la publication » et enregistrer.</li>';
    echo '<li>Ouvrir <code>assets/js/mesure.js</code> et renseigner l\\'identifiant de mesure '
       . 'pour compter les demandes de devis.</li>';
    echo '<li>Search Console : renvoyer <code>' . esc_html(home_url('/sitemap.xml')) . '</code>.</li>';
    echo '</ol>';

    echo '</div>';
}
'''

GABARIT = '''<?php
/**
 * Le gabarit d'une page du site : un document complet, identique à celui qui a
 * été conçu et contrôlé. wp_head() et wp_footer() sont appelés pour que les
 * autres extensions continuent de fonctionner.
 */

if (!defined('ABSPATH')) {
    exit;
}

?><!DOCTYPE html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo('charset'); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?> data-gabarit="<?php echo esc_attr(get_post_meta(get_the_ID(), '_aec_gabarit', true)); ?>">

<?php echo aec_chassis('entete'); ?>

<?php echo aec_fil_dariane(); ?>

<main id="contenu">
<?php
while (have_posts()) {
    the_post();
    the_content();
}
?>
</main>

<?php echo aec_chassis('pied'); ?>

<?php wp_footer(); ?>
</body>
</html>
'''

GABARIT_404 = '''<?php
/**
 * La page « introuvable », au gabarit du site.
 *
 * Sans elle, WordPress sert la page d'erreur du thème : un document nu qui
 * déballe la liste brute des 42 titres et ne ressemble en rien au site. C'est
 * la surface qu'un visiteur atteint le plus souvent par erreur — un lien
 * périmé, une adresse mal recopiée — et la première impression s'y joue.
 */

if (!defined('ABSPATH')) {
    exit;
}

status_header(404);

?><!DOCTYPE html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo('charset'); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?> data-gabarit="introuvable">

<?php echo aec_chassis('entete'); ?>

<main id="contenu">
<?php echo aec_chassis('erreur404'); ?>
</main>

<?php echo aec_chassis('pied'); ?>

<?php wp_footer(); ?>
</body>
</html>
'''

DESINSTALLATION = '''<?php
/**
 * Désinstallation.
 *
 * Supprimer l'extension ne supprime pas le site : les 42 pages restent en base,
 * avec leur contenu. Seuls les réglages propres à l'extension sont retirés.
 * Effacer les pages depuis un script de désinstallation serait le meilleur
 * moyen de perdre le site sur une fausse manœuvre.
 */

if (!defined('WP_UNINSTALL_PLUGIN')) {
    exit;
}

delete_option('aec_version');
delete_option('aec_pages');
'''


# --------------------------------------------------------------------------- #

def ecrire(chemin: Path, contenu: str):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")


def construire():
    site, pages, entete, pied, erreur404 = donnees_des_pages()

    shutil.rmtree(PLUGIN, ignore_errors=True)
    PLUGIN.mkdir(parents=True)

    # Les fichiers PHP
    ecrire(PLUGIN / "art-et-confort.php", PRINCIPAL.format(version=VERSION))
    ecrire(PLUGIN / "inc" / "donnees.php", DONNEES)
    ecrire(PLUGIN / "inc" / "installation.php", INSTALLATION)
    ecrire(PLUGIN / "inc" / "rendu.php", RENDU)
    ecrire(PLUGIN / "inc" / "redirections.php", REDIRECTIONS)
    ecrire(PLUGIN / "inc" / "plan-du-site.php", PLAN)
    ecrire(PLUGIN / "inc" / "admin.php", ADMIN)
    ecrire(PLUGIN / "templates" / "page.php", GABARIT)
    ecrire(PLUGIN / "templates" / "404.php", GABARIT_404)
    ecrire(PLUGIN / "uninstall.php", DESINSTALLATION)

    # Les données
    ecrire(PLUGIN / "data" / "pages.json",
           json.dumps(pages, ensure_ascii=False, indent=1))
    ecrire(PLUGIN / "data" / "chassis.json",
           json.dumps({"entete": entete, "pied": pied, "erreur404": erreur404},
                      ensure_ascii=False, indent=1))
    ecrire(PLUGIN / "data" / "redirections.json",
           json.dumps(dict(build.redirections()), ensure_ascii=False, indent=1))

    # Les fichiers du site
    for dossier in ("css", "js", "images"):
        shutil.copytree(RACINE / dossier, PLUGIN / "assets" / dossier)

    ecrire(PLUGIN / "readme.txt", readme(pages))

    zip_chemin = SORTIE / "art-et-confort.zip"
    with zipfile.ZipFile(zip_chemin, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as paquet:
        for fichier in sorted(PLUGIN.rglob("*")):
            if fichier.is_file():
                paquet.write(fichier, fichier.relative_to(SORTIE))

    return pages, zip_chemin


def readme(pages) -> str:
    gabarits = {}
    for page in pages:
        gabarits[page["gabarit"]] = gabarits.get(page["gabarit"], 0) + 1
    detail = ", ".join(f"{n} {g}" for g, n in sorted(gabarits.items()))

    return f"""=== Art et Confort — le site ===
Version: {VERSION}
Requires at least: 6.0
Requires PHP: 7.4
License: GPL-2.0-or-later

Le site complet d'Art et Confort, posé dans WordPress en une activation.

== Ce que l'extension installe ==

{len(pages)} pages ({detail}), avec leur hiérarchie :
  /installation/
  /installation/installation-pompe-a-chaleur/
  /entretien/contrat-entretien-chaudiere/
  /zone-intervention/plombier-chauffagiste-wingles/
  …

Et, sur chacune :
  · le titre et le résumé affichés par Google, tenus sous la largeur où il coupe
  · la balise canonique
  · le fil d'Ariane, affiché et balisé
  · les données structurées : l'entreprise, sa note 5/5 sur 47 avis, la
    prestation, les questions fréquentes
  · la charte graphique du site et son menu

Plus, pour le site entier :
  · les 43 redirections de l'ancienne structure /pages/x.html
  · le plan du site, à /sitemap.xml
  · le comptage des demandes de devis (identifiant à renseigner)

== Installation ==

1. Extensions → Ajouter → Téléverser une extension → choisir art-et-confort.zip
2. Installer, puis Activer. Les {len(pages)} pages sont créées à l'activation.
3. Réglages → Permaliens : vérifier « Titre de la publication », puis Enregistrer.
4. Ouvrir le site. C'est en ligne.

== Bon à savoir ==

Désactiver ou supprimer l'extension NE SUPPRIME PAS les pages : elles restent
en base avec leur contenu. Seul l'habillage et le balisage s'arrêtent.

Le bouton « Reposer les 42 pages » du menu Art et Confort remet les pages à
l'état livré. Il écrase les modifications faites à la main dans l'éditeur.

== Ce qui attend l'artisan ==

Les blocs « Nos dernières interventions » des 12 pages de commune ne sont pas
publiés : ils attendent 3 chantiers réels et une photo par commune. C'est ce
qui rend ces pages différentes les unes des autres.

Aucun tarif n'est affiché : le site ne porte que ce que l'artisan a déjà écrit.
"""


def main():
    pages, paquet = construire()

    fichiers = sum(1 for f in PLUGIN.rglob("*") if f.is_file())
    poids = paquet.stat().st_size

    print(f"Extension construite : {len(pages)} pages, {fichiers} fichiers")
    print(f"  {PLUGIN.relative_to(RACINE)}/")
    print(f"  {paquet.relative_to(RACINE)}  ({poids // 1024} Ko)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
