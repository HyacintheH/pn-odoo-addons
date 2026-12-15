import base64

from odoo.tools import file_open

# Pages of the website module (or created by the website itself): a data file of
# this module cannot update them, so their SEO texts are written by code.
PAGE_META = {
    "/": {
        "en_US": {
            "website_meta_title": "Holiday house facing Sées cathedral",
            "website_meta_description": (
                "Bright holiday house facing the cathedral of Sées, Normandy: "
                "3 bedrooms, garden, garage, fibre Wi-Fi. Up to 6 guests and a baby. "
                "Book direct."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Hébergement à Sées, maison face à la cathédrale",
            "website_meta_description": (
                "Maison de vacances face à la cathédrale de Sées (Orne) : 3 chambres, "
                "jardin, garage, Wi-Fi fibre, 6 voyageurs et un bébé. "
                "Réservez en direct."
            ),
        },
    },
    "/a-propos": {
        "en_US": {
            "website_meta_title": "The house, the equipment and guest reviews",
            "website_meta_description": (
                "Discover the house, its equipment and what our guests say. In "
                "Sées, minutes from the A28 and A88 motorways."
            ),
        },
        "fr_FR": {
            "website_meta_title": "La maison, les équipements et les avis",
            "website_meta_description": (
                "Découvrez la maison, ses équipements et les avis de nos "
                "voyageurs. À Sées, à quelques minutes des autoroutes A28 et A88."
            ),
        },
    },
    "/alencon": {
        "en_US": {
            "website_meta_title": "Alençon: lace and old streets near Sées",
            "website_meta_description": (
                "Visit Alençon, 25 minutes from Sées: its lace, its museum and its old centre."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Alençon : dentelle et vieilles rues près de Sées",
            "website_meta_description": (
                "Visiter Alençon à 25 minutes de Sées : sa dentelle, son musée "
                "et son centre ancien."
            ),
        },
    },
    "/le-perche": {
        "en_US": {
            "website_meta_title": "The Perche near Sées: manors, forests and small towns",
            "website_meta_description": (
                "Discover the Perche regional nature park, 45 minutes from Sées."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Le Perche près de Sées : manoirs, forêts et petites villes",
            "website_meta_description": (
                "Découvrir le parc naturel régional du Perche, à 45 minutes de Sées."
            ),
        },
    },
    "/mont-saint-michel": {
        "en_US": {
            "website_meta_title": "Mont-Saint-Michel from Sées: a day trip",
            "website_meta_description": (
                "Plan a day at the Mont-Saint-Michel from Sées, about two hours by car."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Mont-Saint-Michel depuis Sées : une journée",
            "website_meta_description": (
                "Organiser une journée au Mont-Saint-Michel depuis Sées, à environ "
                "deux heures de route."
            ),
        },
    },
    "/week-end-normandie": {
        "en_US": {
            "website_meta_title": "A weekend in Normandy: Sées, Alençon, the Perche",
            "website_meta_description": (
                "Ideas for a weekend in Normandy from Sées: the town on foot, "
                "Alençon and its lace, the Perche and a day at the Mont-Saint-Michel."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Un week-end en Normandie : Sées, Alençon, le Perche",
            "website_meta_description": (
                "Idées de week-end en Normandie depuis Sées : la ville à pied, "
                "Alençon et sa dentelle, le Perche et une journée au "
                "Mont-Saint-Michel."
            ),
        },
    },
    "/activites": {
        "en_US": {
            "website_meta_title": "What to do around Sées",
            "website_meta_description": (
                "Cathedral, museums, parks, the Normandie-Maine natural park, "
                "Haras national du Pin: ideas for visits and walks around Sées."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Que faire autour de Sées",
            "website_meta_description": (
                "Cathédrale, musée, parcs, parc naturel régional Normandie-Maine, "
                "haras national du Pin : idées de visites et de balades autour de "
                "Sées."
            ),
        },
    },
    "/studio-enregistrement-musique-normandie": {
        "en_US": {
            "website_meta_title": "Artist residency and recording studio in Normandy",
            "website_meta_description": (
                "A house for creation: plug in your equipment and record in a "
                "space with controlled acoustics, in Sées, Normandy."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Résidence d'artistes et studio d'enregistrement en Normandie",
            "website_meta_description": (
                "Un lieu pensé pour la création : branchez votre matériel et "
                "enregistrez dans un espace à l'acoustique maîtrisée, à Sées en "
                "Normandie."
            ),
        },
    },
    "/reserver": {
        "en_US": {
            "website_meta_title": "Book your stay",
            "website_meta_description": (
                "Book the holiday house in Sées: dates, price and booking conditions."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Réserver votre séjour",
            "website_meta_description": (
                "Réservez la maison de vacances à Sées : dates, tarif et "
                "conditions de réservation."
            ),
        },
    },
    "/faq": {
        "en_US": {
            "website_meta_title": "Frequently asked questions",
            "website_meta_description": (
                "Capacity, rates, equipment, pets, holiday vouchers, tourist tax "
                "and how to book: answers about the house in Sées."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Questions fréquentes",
            "website_meta_description": (
                "Capacité, tarifs, équipements, animaux, chèques-vacances, taxe de "
                "séjour et réservation : les réponses sur la maison à Sées."
            ),
        },
    },
    "/mentions-legales": {
        "en_US": {
            "website_meta_title": "Legal notice",
            "website_meta_description": (
                "Legal notice of Pause Normande: publisher, host and tourist "
                "accommodation registration."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Mentions légales",
            "website_meta_description": (
                "Mentions légales de Pause Normande : éditeur, hébergeur et "
                "enregistrement du meublé de tourisme."
            ),
        },
    },
    "/conditions-de-location": {
        "en_US": {
            "website_meta_title": "Rental terms",
            "website_meta_description": (
                "Rental terms of the holiday house in Sées: booking, payment, "
                "cancellation, arrival and house rules."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Conditions de location",
            "website_meta_description": (
                "Conditions de location de la maison de vacances à Sées : "
                "réservation, paiement, annulation, arrivée et règlement."
            ),
        },
    },
    "/confidentialite": {
        "en_US": {
            "website_meta_title": "Privacy and cookies",
            "website_meta_description": (
                "How Pause Normande handles your personal data and cookies when "
                "you visit the site or book."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Confidentialité et cookies",
            "website_meta_description": (
                "Comment Pause Normande traite vos données personnelles et les "
                "cookies lors de la visite du site ou d'une réservation."
            ),
        },
    },
    "/contactus": {
        "en_US": {
            "website_meta_title": "Contact us",
            "website_meta_description": (
                "Contact Pause Normande: ask about dates, the house or a stay "
                "dedicated to music, we reply quickly."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Contactez-nous",
            "website_meta_description": (
                "Contactez Pause Normande : dates, questions sur la maison ou séjour "
                "dédié à la musique, nous répondons rapidement."
            ),
        },
    },
}
SOCIAL_IMAGE = "pn_website/static/src/img/hero-garden.jpg"


def set_pages_meta(env):
    """Title and description of the pages that a data file cannot update.

    The website also holds its own copy of each of them: write every page of the
    URL, in each installed language.
    """
    pages = env["website.page"].with_context(active_test=False)
    active = env["res.lang"].search([("active", "=", True)]).mapped("code")
    for url, languages in PAGE_META.items():
        found = pages.search([("url", "=", url)])
        for code, values in languages.items():
            if code in active:
                found.with_context(lang=code).write(values)


def set_social_image(env):
    """Image shown when a page is shared, unless one has been chosen."""
    for website in env["website"].search([]):
        if not website.social_default_image:
            with file_open(SOCIAL_IMAGE, "rb") as image:
                website.social_default_image = base64.b64encode(image.read())


def enable_english(env):
    """Offer the site in English too: language selector and hreflang links."""
    english = env["res.lang"]._activate_lang("en_US")
    english.name = "English"
    for website in env["website"].search([]):
        website.language_ids |= english


def set_seo(env):
    set_pages_meta(env)
    set_social_image(env)


def post_init_hook(env):
    """French by default and English, cookie notice on."""
    website = env.ref("website.default_website")
    langs = env["res.lang"].search([("code", "in", ["fr_FR", "en_US"])])
    website.language_ids = [(6, 0, langs.ids)]
    french = langs.filtered(lambda lang: lang.code == "fr_FR")
    if french:
        website.default_lang_id = french
    website.cookies_bar = True
    set_seo(env)
