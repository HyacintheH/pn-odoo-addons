import json
import re

from markupsafe import Markup
from odoo import models

HERO_IMAGE = "/pn_website/static/src/img/hero-garden.jpg"
AMENITIES = ["Wi-Fi", "Kitchen", "Garden", "Garage"]


class Website(models.Model):
    _inherit = "website"

    def pn_contact(self):
        """Phone and WhatsApp links built from the company phone number."""
        self.ensure_one()
        phone = (self.company_id.phone or "").strip()
        digits = re.sub(r"\D", "", phone)
        if not digits:
            return {}
        if phone.startswith("+"):
            international = digits
        elif digits.startswith("00"):
            international = digits[2:]
        elif digits.startswith("0"):
            international = "33" + digits[1:]
        else:
            international = digits
        return {
            "phone": phone,
            "tel": f"tel:+{international}",
            "whatsapp": f"https://wa.me/{international}",
        }

    def pn_studio_offer(self):
        """Prices of the house and studio package, for the studio page."""
        self.ensure_one()
        booking = self.env["pn.booking"].sudo()
        return {
            "two": booking._studio_price(2),
            "three": booking._studio_price(3),
            "seven": booking._studio_price(7),
            "extra": booking._studio_param("night_price"),
        }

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
                "Furnished tourist accommodation close to the cathedral of Sées, "
                "Normandy."
            ),
            "url": base,
            "image": base + HERO_IMAGE,
            "address": {key: value for key, value in address.items() if value},
            "telephone": company.phone,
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
