<?php
/**
 * Lecture de la source : data/pages.json porte les 42 pages, data/chassis.json
 * l'en-tête et le pied de page, data/redirections.json les 43 redirections.
 *
 * Ces fichiers sont lus à l'activation, et seulement là : ensuite tout vit dans
 * la base de données WordPress, où le client peut modifier les pages.
 */

if (!defined('ABSPATH')) {
    exit;
}

function aec_lire_json($nom)
{
    $chemin = AEC_CHEMIN . 'data/' . $nom . '.json';
    if (!file_exists($chemin)) {
        return [];
    }
    $donnees = json_decode(file_get_contents($chemin), true);
    return is_array($donnees) ? $donnees : [];
}

/** Remplace le jeton par l'adresse réelle des fichiers de l'extension. */
function aec_adresses($html)
{
    return str_replace('%%AEC_ASSETS%%', AEC_ASSETS, (string) $html);
}
