<?php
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
