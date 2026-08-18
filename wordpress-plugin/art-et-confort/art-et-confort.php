<?php
/**
 * Plugin Name:       Art et Confort — le site
 * Plugin URI:        https://art-et-confort.com
 * Description:       Pose le site complet d'Art et Confort : les 42 pages et leur hiérarchie, le balisage pour Google, les données structurées, la charte graphique, le menu, les 43 redirections de l'ancienne structure et le plan du site. Tout est créé à l'activation ; rien n'est écrit sur le serveur à la main.
 * Version:           1.0.0
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Author:            Rémi Oravec
 * License:           GPL-2.0-or-later
 * Text Domain:       art-et-confort
 */

if (!defined('ABSPATH')) {
    exit;
}

define('AEC_VERSION', '1.0.0');
define('AEC_FICHIER', __FILE__);
define('AEC_CHEMIN', plugin_dir_path(__FILE__));
define('AEC_URL', plugin_dir_url(__FILE__));
define('AEC_ASSETS', rtrim(plugin_dir_url(__FILE__), '/') . '/assets');

/** La marque qui dit « cette page appartient au site, elle se rend avec notre gabarit ». */
define('AEC_MARQUE', '_aec_page');

require_once AEC_CHEMIN . 'inc/donnees.php';
require_once AEC_CHEMIN . 'inc/installation.php';
require_once AEC_CHEMIN . 'inc/rendu.php';
require_once AEC_CHEMIN . 'inc/redirections.php';
require_once AEC_CHEMIN . 'inc/plan-du-site.php';
require_once AEC_CHEMIN . 'inc/admin.php';

register_activation_hook(__FILE__, 'aec_activer');
register_deactivation_hook(__FILE__, 'aec_desactiver');
