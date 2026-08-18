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
