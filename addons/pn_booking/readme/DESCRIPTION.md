Une fiche **réservation** pour tous les séjours, quelle que soit la source
(Airbnb, Booking, Abritel ou Direct). Elle remplace le fichier de suivi Excel.

- **Plateformes** : chaque séjour importé par `pn_channel_ical` crée une
  réservation « À compléter » (voyageur, montants, heures de ménage). Un séjour
  annulé par la plateforme annule la réservation.
- **Direct** : devis (nuitées, ménage, taxe de séjour des adultes), acompte de
  30 %, facture et e-mails (confirmation, solde à J-30, arrivée à J-2). Les
  dates confirmées sont publiées vers les plateformes par le canal « Direct ».
- **Disponibilité** : une réservation directe est refusée si ses dates
  chevauchent un autre séjour. Un départ et une arrivée le même jour sont permis.
- **Analyse** : tableau croisé par mois et par source (nuits, brut, net, taxe de
  séjour, gain).
- **Factures** : chaque réservation est reliée à sa facture client (et, pour une
  plateforme, à la facture mensuelle de commission). Tant qu'un séjour n'est pas
  facturé pour de bon, une **facture prévisionnelle** en brouillon le représente ;
  elle suit la réservation et devient réelle quand on la valide.
- **Devis et factures de séjour** : dates, adultes et enfants sur le devis et la
  facture, taxe de séjour calculée (adultes × nuits), acompte de 30 % optionnel,
  RIB sur les PDF.
