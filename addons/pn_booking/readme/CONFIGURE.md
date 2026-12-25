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
