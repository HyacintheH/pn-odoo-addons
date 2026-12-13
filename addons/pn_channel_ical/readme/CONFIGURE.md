Les adresses des flux sont des secrets : elles se saisissent dans l'interface
(Location > Configuration > Canaux), jamais dans le code.

1. Récupérer dans l'extranet de chaque plateforme l'adresse iCal d'export du
   calendrier du logement, puis la coller dans « Import URL » du canal
   correspondant. L'adresse doit commencer par `https://`.
2. Cliquer sur « Synchroniser maintenant » : l'état de la dernière
   synchronisation s'affiche sur la fiche.
3. Pour que les plateformes lisent Odoo, copier « Export URL » de chaque canal
   dans le réglage d'import de calendrier de la plateforme correspondante.
   « Régénérer l'adresse d'export » invalide l'ancienne adresse.

Les adresses d'export utilisent le paramètre système `web.base.url`.
