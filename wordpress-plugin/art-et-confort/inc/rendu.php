<?php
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
        printf('<link rel="icon" href="%1$s/images/favicon.ico" sizes="any">' . "
"
             . '<link rel="apple-touch-icon" sizes="180x180" href="%1$s/images/apple-touch-icon.png">' . "
"
             . '<meta name="theme-color" content="#0490ac">' . "
", AEC_ASSETS);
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

    echo "\n" . implode("\n", $lignes) . "\n";

    if ($jsonld) {
        echo '<script type="application/ld+json">' . "\n" . $jsonld . "\n" . '</script>' . "\n";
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

    return '<nav class="fil-ariane" aria-label="Fil d\'Ariane"><div class="container"><ol>'
        . implode('', $elements) . '</ol></div></nav>';
}
