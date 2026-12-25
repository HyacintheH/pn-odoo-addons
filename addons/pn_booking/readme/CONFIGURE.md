1. **Tarif** : le prix de la nuit vient de l'article « Nuitée » (Ventes >
   Produits). Il se modifie réservation par réservation pour un prix négocié.
   Régler aussi « Frais de ménage » et « Taxe de séjour » (tarif par adulte et
   par nuit, les mineurs sont exonérés).
2. **Ménage** : le coût horaire vaut 15 € par défaut. Pour le changer, créer le
   paramètre système `pn_booking.cleaning_hourly_rate` (Paramètres > Technique).
3. **E-mails** : adapter les trois modèles (Paramètres > Technique > Modèles
   d'e-mail, « Booking: … »). Les instructions d'arrivée n'y figurent pas par
   défaut : les saisir dans le modèle, jamais dans le code.
4. **Paiement par carte** : installer `payment_stripe`, puis saisir les clés
   Stripe dans Facturation > Configuration > Fournisseurs de paiement (mode
   test d'abord). Les clés ne se saisissent que dans l'interface.
5. **Forfait maison et studio d'enregistrement** : la case « Studio
   d'enregistrement » d'une réservation directe ajoute au devis une ligne
   « Studio d'enregistrement » qui complète les nuitées pour atteindre le prix
   du forfait : 500 € pour 3 nuits, puis 125 € par nuit supplémentaire (donc
   375 € pour 2 nuits et 1 000 € pour 7 nuits). Les paramètres système
   `pn_booking.studio_base_price` (500), `pn_booking.studio_base_nights` (3)
   et `pn_booking.studio_night_price` (125) les modifient. Le ménage du studio
   ajoute `pn_booking.studio_cleaning_hours` (2 h par défaut) aux heures de
   ménage de la réservation.
6. **E-mails aux voyageurs (réservations directes)** : renseigner la société
   (Paramètres > Sociétés) : adresse, « Code de la boîte à clés » (4 chiffres,
   envoyé la veille de l'arrivée), « Co-hôte » (contact dont le nom et le
   téléphone figurent dans l'e-mail) et « Signature des e-mails ». Rien de
   cela n'est dans le dépôt. Les cinq modèles « Booking: … » se retouchent dans
   Paramètres > Technique > Modèles d'e-mail. L'envoi se fait par une tâche
   planifiée quotidienne, vers 17 h.
   Pour l'e-mail d'après séjour, saisir aussi la « Page d'avis » (adresse https,
   par exemple la page Google Maps de la maison). Le prénom du voyageur
   (« Prénom » sur sa fiche contact) sert à la formule d'appel ; le formulaire du
   site le demande, et à défaut c'est le nom complet qui est utilisé.
