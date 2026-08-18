<?php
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

    echo '<h2>Ce que l\'extension tient à jour</h2><ul style="list-style:disc;margin-left:1.5em">';
    foreach ([
        'Les 42 pages et leur hiérarchie : /entretien/contrat-entretien-chaudiere/',
        'Le titre et le résumé affichés par Google, page par page',
        'La balise canonique, le fil d\'Ariane balisé et les données structurées',
        'Les 43 redirections de l\'ancienne structure /pages/x.html',
        'Le plan du site, à /sitemap.xml',
        'La charte graphique et le menu',
    ] as $ligne) {
        echo '<li>' . $ligne . '</li>';
    }
    echo '</ul>';

    echo '<h2>Reposer les pages</h2>';
    echo '<p>À utiliser après une mise à jour de l\'extension, ou si une page a été '
       . 'supprimée par erreur. Les pages existantes sont mises à jour, pas dupliquées. '
       . '<strong>Les modifications faites à la main dans l\'éditeur seront écrasées.</strong></p>';
    echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
    wp_nonce_field('aec_reposer');
    echo '<input type="hidden" name="action" value="aec_reposer">';
    submit_button('Reposer les 42 pages', 'secondary');
    echo '</form>';

    echo '<h2>À faire une fois</h2><ol style="list-style:decimal;margin-left:1.5em">';
    echo '<li>Réglages → Permaliens : vérifier « Titre de la publication » et enregistrer.</li>';
    echo '<li>Ouvrir <code>assets/js/mesure.js</code> et renseigner l\'identifiant de mesure '
       . 'pour compter les demandes de devis.</li>';
    echo '<li>Search Console : renvoyer <code>' . esc_html(home_url('/sitemap.xml')) . '</code>.</li>';
    echo '</ol>';

    echo '</div>';
}
