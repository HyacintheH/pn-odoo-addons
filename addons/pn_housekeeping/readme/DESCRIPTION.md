Heures de ménage de la concierge et facture mensuelle.

- Chaque séjour confirmé crée une présence (`hr.attendance`) le jour du départ :
  6 h en standard, 2 h après un séjour propriétaire, 0 h si le même voyageur
  enchaîne un autre séjour.
- Le mois de ménage totalise les heures, calcule le montant (heures × taux) et
  crée la facture fournisseur en brouillon. Un récapitulatif PDF aide à déclarer
  les heures au service d'emploi à domicile.
- Le voyageur ne paie jamais le ménage : il est compris dans le prix.
