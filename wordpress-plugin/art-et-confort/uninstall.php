<?php
/**
 * Désinstallation.
 *
 * Supprimer l'extension ne supprime pas le site : les 42 pages restent en base,
 * avec leur contenu. Seuls les réglages propres à l'extension sont retirés.
 * Effacer les pages depuis un script de désinstallation serait le meilleur
 * moyen de perdre le site sur une fausse manœuvre.
 */

if (!defined('WP_UNINSTALL_PLUGIN')) {
    exit;
}

delete_option('aec_version');
delete_option('aec_pages');
