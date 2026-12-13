# pn-odoo-addons

Modules Odoo 19 Community pour la gestion d'une location courte durée.

| Module | Rôle | État |
|---|---|---|
| `pn_channel_ical` | Synchronisation iCal avec les plateformes de réservation | prévu |
| `pn_booking` | Disponibilités, tarifs et réservation en ligne | prévu |
| `pn_cesu` | Rapport mensuel des heures (CESU) | envisagé |

## Contenu

- `addons/` : modules maison.
- `Dockerfile`, `requirements.txt` : image Odoo avec les modules OCA et les modules maison, publiée sur GHCR (`pn-odoo:19.0`).
- `dev/compose.yml` : environnement jetable (`docker compose -f dev/compose.yml up`, puis <http://localhost:8069>).
- `dev/ci-test.sh` : installation des modules et tests, lancé par la CI.

Dépôt **public** : aucune donnée personnelle, aucune information d'infrastructure, aucun secret.

## Licence

[AGPL-3.0](LICENSE) ou ultérieure.
