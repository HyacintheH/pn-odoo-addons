# pn-odoo-addons

Modules Odoo 19 Community pour la gestion d'une location courte durée.

| Module | Rôle | État |
|---|---|---|
| `pn_base` | Socle fonctionnel : articles de location et d'achat, modules de vente, facturation, achat et RH | disponible (installé en production) |
| `pn_channel_ical` | Synchronisation iCal avec les plateformes de réservation (import, export, alerte de double réservation) | en cours (phase 3) |
| `pn_booking` | Réservations de toutes les sources, devis et acompte, suivi des montants (remplace le fichier Excel) | en production (phase 4) |
| `pn_housekeeping` | Heures de ménage de la concierge (présences par séjour), mois de ménage, facture fournisseur et récapitulatif | en production (phase 6) |
| `pn_fin_dashboard` | Pilotage financier : CA, achats, marge, croissance, encours, concentration des clients et fournisseurs (tableau de bord et analyse) | en production (phase 7) |
| `pn_website` | Site web : pages en français et en anglais, mentions légales, référencement | en cours (phase 5) |
| `pn_platform_import` | Import de l'export des revenus d'une plateforme (Airbnb) dans les réservations, factures de commission en brouillon | en production |
| `pn_content` | Article de blog hebdomadaire rédigé par Gemini en brouillon, puis posts Facebook et Instagram à la publication | en cours |

## Contenu

- `addons/` : modules maison.
- `Dockerfile`, `requirements.txt` : image Odoo avec les modules OCA et les modules maison, publiée sur GHCR (`pn-odoo:19.0`).
- `dev/compose.yml` : environnement jetable (`docker compose -f dev/compose.yml up`, puis <http://localhost:8069>).
- `dev/ci-test.sh` : installation des modules et tests, lancé par la CI.

Dépôt **public** : aucune donnée personnelle, aucune information d'infrastructure, aucun secret.

## Licence

[AGPL-3.0](LICENSE) ou ultérieure.

## Intégration continue

- `pre-commit` et `test` s'exécutent sur chaque PR ; `image` publie `ghcr.io/hyacintheh/pn-odoo` (paquet public) à chaque push sur `main`.
- Dependabot met à jour l'image, les dépendances Python et les actions GitHub, mais ignore les versions majeures d'Odoo (le projet reste en 19.0).
- `main` est protégée : PR obligatoire avec `pre-commit` et `test` verts.
