<?php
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
    // est encodé é, et update_post_meta retire l'antislash au passage — il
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
