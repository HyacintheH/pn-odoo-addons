import json

from markupsafe import Markup
from odoo import models

HERO_IMAGE = "/pn_website/static/src/img/hero-garden.jpg"
AMENITIES = ["Wi-Fi", "Kitchen", "Garden", "Garage"]


class Website(models.Model):
    _inherit = "website"

    def pn_json_ld(self):
        """Structured data of the house for the search engines, from the company."""
        self.ensure_one()
        company = self.company_id
        base = self.get_base_url()
        address = {
            "@type": "PostalAddress",
            "streetAddress": company.street,
            "postalCode": company.zip,
            "addressLocality": company.city,
            "addressCountry": company.country_id.code,
        }
        data = {
            "@context": "https://schema.org",
            "@type": "LodgingBusiness",
            "name": company.name or self.name,
            "description": self.env._(
                "Furnished tourist accommodation facing the cathedral of Sées, "
                "Normandy."
            ),
            "url": base,
            "image": base + HERO_IMAGE,
            "address": {key: value for key, value in address.items() if value},
            "telephone": company.phone,
            "email": company.email,
            "numberOfRooms": 3,
            "occupancy": {"@type": "QuantitativeValue", "maxValue": 6},
            "starRating": {"@type": "Rating", "ratingValue": 3},
            "amenityFeature": [
                {"@type": "LocationFeatureSpecification", "name": name, "value": True}
                for name in AMENITIES
            ],
            "sameAs": [
                url for url in (self.social_facebook, self.social_instagram) if url
            ],
        }
        data = {key: value for key, value in data.items() if value}
        # Keep the JSON safe inside a script element.
        return Markup(json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))
