Synchronise les calendriers des plateformes de réservation (Airbnb, Booking,
Abritel) avec Odoo grâce au format iCal.

- **Import** : toutes les 15 minutes, Odoo lit le flux iCal de chaque
  plateforme et enregistre les séjours (arrivée, départ). Un séjour annulé
  par la plateforme est marqué annulé, jamais supprimé.
- **Export** : chaque plateforme reçoit une adresse iCal qui publie les dates
  occupées sur **les autres** plateformes et dans le canal « Propriétaires ».
  Seules les dates sortent d'Odoo (« Indisponible »), aucune donnée de
  voyageur.
- **Canal « Propriétaires »** : séjours personnels et travaux, saisis à la
  main dans Odoo et publiés vers toutes les plateformes.
- **Alerte** : une double réservation entre deux canaux crée une activité et
  envoie un e-mail à l'administrateur. Un départ et une arrivée le même jour
  ne sont pas un chevauchement.
