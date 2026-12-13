**Voir les occupations** : Location > Occupancy (calendrier, liste). Une ligne
en rouge signale un chevauchement entre deux canaux.

**Séjours personnels et travaux** : Location > Owner stays and works > Nouveau.
Renseigner l'arrivée et le départ. Le jour de départ n'est pas occupé : un
séjour du 5 au 8 laisse la nuit du 8 libre. Ces dates sont publiées vers
Airbnb, Booking et Abritel à leur prochaine lecture (souvent quelques heures).

**En cas d'alerte « Double booking detected »** : une activité apparaît sur le
canal concerné et un e-mail est envoyé. Annuler l'un des deux séjours sur la
plateforme concernée ; la synchronisation suivante le marque annulé dans Odoo.

**Synchronisation en échec** : le message de la dernière erreur est sur la
fiche du canal. Après trois échecs consécutifs, une activité est créée.
Un flux soudain vide alors que des séjours à venir sont connus est refusé
(les séjours ne sont pas annulés).

**Mise en route** : laisser d'abord les plateformes se synchroniser entre
elles pendant une à deux semaines pendant qu'Odoo importe seulement. Comparer
le calendrier d'Odoo avec celui des plateformes, puis remplacer sur chaque
plateforme les imports des autres plateformes par l'adresse d'export du canal.

**Fermetures qui ne sont pas des séjours** : une plateforme peut exporter des
dates fermées (par exemple au-delà de son horizon de réservation). Dans la
liste Occupation, activer la colonne « Ignoré » sur ces lignes : elles restent
visibles mais ne sont ni publiées vers les autres plateformes, ni comptées
dans les alertes de chevauchement. Une nouvelle synchronisation ne retire pas
cette case.
