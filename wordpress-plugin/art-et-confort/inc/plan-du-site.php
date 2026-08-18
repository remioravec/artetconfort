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
    $sortie = "User-agent: *\nAllow: /\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\n\n";
    $sortie .= 'Sitemap: ' . home_url('/sitemap.xml') . "\n";
    return $sortie;
}, 20);
