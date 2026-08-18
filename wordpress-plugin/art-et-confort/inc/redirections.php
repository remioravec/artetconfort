<?php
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
