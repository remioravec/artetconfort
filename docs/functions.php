<?php
/**
 * Art et Confort — fonctions du thème.
 * Trois choses seulement : la charte du site, les données structurées par gabarit,
 * et l'exposition des métas SEO à l'API REST (sans quoi push_wordpress.py ne peut rien écrire).
 */

add_action('wp_enqueue_scripts', function () {
    wp_enqueue_style('aec-parent', get_template_directory_uri() . '/style.css');
    wp_enqueue_style('aec-site', get_stylesheet_directory_uri() . '/style-site.css', ['aec-parent'], '1.0');
    wp_enqueue_style('aec-inter', 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap', [], null);
    wp_enqueue_style('aec-fa', 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css', [], null);
});

/**
 * Sans ce bloc, l'API REST refuse les champs meta : le titre et le résumé
 * partiraient dans le vide et la page serait publiée sans balisage.
 */
add_action('init', function () {
    foreach (['rank_math_title', 'rank_math_description', '_yoast_wpseo_title', '_yoast_wpseo_metadesc'] as $cle) {
        register_post_meta('page', $cle, [
            'show_in_rest'  => true,
            'single'        => true,
            'type'          => 'string',
            'auth_callback' => function () { return current_user_can('edit_posts'); },
        ]);
    }
});

/** LocalBusiness sur toutes les pages — l'entité, une seule fois, au bon endroit. */
add_action('wp_head', function () {
    $ld = [
        '@context' => 'https://schema.org',
        '@type'    => 'Plumber',
        'name'     => 'Art et Confort',
        'url'      => home_url('/'),
        'telephone'=> '+33688803229',
        'priceRange' => '€€',
        'address'  => [
            '@type' => 'PostalAddress',
            'streetAddress'   => '28 Rue Casimir Beugnet',
            'addressLocality' => 'Auchy-les-Mines',
            'postalCode'      => '62138',
            'addressCountry'  => 'FR',
        ],
        'geo' => ['@type' => 'GeoCoordinates', 'latitude' => 50.5083, 'longitude' => 2.7833],
        'aggregateRating' => [
            '@type' => 'AggregateRating', 'ratingValue' => '5',
            'reviewCount' => '47', 'bestRating' => '5',
        ],
    ];
    echo "\n<script type=\"application/ld+json\">" . wp_json_encode($ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "</script>\n";
});

/** Fil d'Ariane balisé, dérivé de la hiérarchie réelle des pages. */
add_action('wp_head', function () {
    if (!is_page()) return;
    $items = [];
    $chaine = array_reverse(get_post_ancestors(get_the_ID()));
    $chaine[] = get_the_ID();
    $items[] = ['@type' => 'ListItem', 'position' => 1, 'name' => 'Accueil', 'item' => home_url('/')];
    foreach ($chaine as $i => $id) {
        $items[] = [
            '@type' => 'ListItem', 'position' => $i + 2,
            'name'  => get_the_title($id), 'item' => get_permalink($id),
        ];
    }
    echo "\n<script type=\"application/ld+json\">" . wp_json_encode(
        ['@context' => 'https://schema.org', '@type' => 'BreadcrumbList', 'itemListElement' => $items],
        JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "</script>\n";
});
