<?php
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
    add_rewrite_rule('^sitemap\.xml$', 'index.php?aec_plan=1', 'top');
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
    if (is_array($regles) && isset($regles['^sitemap\.xml$'])) {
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
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";

    foreach ($lignes as $ligne) {
        printf(
            "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n"
            . "    <changefreq>%s</changefreq>\n    <priority>%s</priority>\n  </url>\n",
            esc_url($ligne['url']), esc_html($ligne['modifiee']),
            esc_html($ligne['frequence']), esc_html($ligne['priorite'])
        );
    }

    echo '</urlset>';
    exit;
});

/** Le plan natif de WordPress ferait doublon avec le nôtre. */
add_filter('wp_sitemaps_enabled', '__return_false');

/** robots.txt annonce le bon plan. */
add_filter('robots_txt', function ($sortie) {
    $sortie = "User-agent: *\nAllow: /\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\n\n";
    $sortie .= 'Sitemap: ' . home_url('/sitemap.xml') . "\n";
    return $sortie;
}, 20);
