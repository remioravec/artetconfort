<?php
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
