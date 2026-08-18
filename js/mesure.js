/* =============================================================
   Art et Confort — mesure des demandes de devis.

   Ticket « Poser le suivi des demandes de devis » de la roadmap
   technique du 15/08/2026 : aujourd'hui rien n'est mesuré, donc
   personne ne peut dire quelle page fait sonner le téléphone.

   Ce fichier compte les trois gestes qui rapportent :

     appel_telephone   un clic sur le numéro (le canal n°1 du métier)
     demande_devis     un formulaire de contact envoyé
     clic_devis        un clic sur un bouton « Devis gratuit »

   Chaque évènement part avec la page d'où il vient et le gabarit
   de cette page. C'est ce qui permet de dire « les 12 pages de
   commune ont produit 9 appels ce mois-ci », et donc d'arbitrer la
   suite de la production.

   ---------------------------------------------------------------
   POUR ACTIVER : remplacer la ligne ci-dessous par l'identifiant
   de mesure Google Analytics 4 du compte (format G-XXXXXXXXXX),
   ou celui du conteneur Tag Manager (GTM-XXXXXXX).

   Tant que la valeur reste vide, le fichier ne charge rien et
   n'envoie rien : aucune requête, aucun cookie, aucun bandeau à
   afficher. Il compte quand même les évènements dans window.dataLayer,
   ce qui permet de vérifier le montage avant d'ouvrir le compte.
   ============================================================= */

var IDENTIFIANT_MESURE = '';

(function () {
  'use strict';

  window.dataLayer = window.dataLayer || [];

  var estGTM = IDENTIFIANT_MESURE.indexOf('GTM-') === 0;
  var estGA4 = IDENTIFIANT_MESURE.indexOf('G-') === 0;

  function gtag() { window.dataLayer.push(arguments); }

  if (estGA4) {
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + IDENTIFIANT_MESURE;
    document.head.appendChild(s);
    gtag('js', new Date());
    gtag('config', IDENTIFIANT_MESURE);
  } else if (estGTM) {
    window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });
    var g = document.createElement('script');
    g.async = true;
    g.src = 'https://www.googletagmanager.com/gtm.js?id=' + IDENTIFIANT_MESURE;
    document.head.appendChild(g);
  }

  /* Le gabarit de la page, lu sur <body data-gabarit="…"> : il permet de
     regrouper les 12 communes ensemble, les 19 prestations ensemble, etc. */
  function gabarit() {
    return document.body.getAttribute('data-gabarit') || 'inconnu';
  }

  function compter(nom, details) {
    var charge = {
      event: nom,
      page_gabarit: gabarit(),
      page_url: window.location.pathname
    };
    for (var cle in details) {
      if (Object.prototype.hasOwnProperty.call(details, cle)) charge[cle] = details[cle];
    }
    window.dataLayer.push(charge);
    if (estGA4) gtag('event', nom, charge);
  }

  document.addEventListener('DOMContentLoaded', function () {

    /* 1. Les appels. C'est le canal principal d'un artisan : sur mobile,
          un clic sur le numéro vaut une demande. */
    document.querySelectorAll('a[href^="tel:"]').forEach(function (lien) {
      lien.addEventListener('click', function () {
        compter('appel_telephone', {
          emplacement: lien.closest('.header') ? 'entete'
            : lien.closest('.footer') ? 'pied'
            : lien.closest('.mobile-phone-sticky') ? 'barre_mobile'
            : 'contenu'
        });
      });
    });

    /* 2. Les clics sur « Devis gratuit ». Ils disent quelles pages donnent
          envie d'aller plus loin, même quand le formulaire n'est pas envoyé. */
    document.querySelectorAll('a[href$="/contact/"], a[href="/contact/"]').forEach(function (lien) {
      lien.addEventListener('click', function () {
        compter('clic_devis', { libelle: (lien.textContent || '').trim().slice(0, 60) });
      });
    });

    /* 3. Le formulaire envoyé. C'est la conversion : à déclarer comme
          évènement clé dans GA4 une fois l'identifiant renseigné. */
    var formulaire = document.getElementById('contact-form');
    if (formulaire) {
      formulaire.addEventListener('submit', function () {
        compter('demande_devis', { methode: 'formulaire' });
      });
    }

    /* Le formulaire part en AJAX : la page de remerciement ne se recharge pas.
       On compte donc aussi l'ouverture de la fenêtre de confirmation, qui est
       le seul signal d'un envoi réellement abouti. */
    var confirmation = document.getElementById('thank-you-modal');
    if (confirmation && window.MutationObserver) {
      new MutationObserver(function () {
        if (confirmation.classList.contains('active')) {
          compter('demande_devis_confirmee', { methode: 'formulaire' });
        }
      }).observe(confirmation, { attributes: true, attributeFilter: ['class'] });
    }
  });
})();
