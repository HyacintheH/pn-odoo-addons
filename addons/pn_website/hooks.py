import base64
import json

from odoo.tools import file_open

from . import seo_translations
from .customer_texts import translate_customer_texts

# Pages of the website module (or created by the website itself): a data file of
# this module cannot update them, so their SEO texts are written by code.
PAGE_META = {
    "/": {
        "en_US": {
            "website_meta_title": "Holiday house next to Sées cathedral",
            "website_meta_description": (
                "Bright holiday house close to the cathedral of Sées, Normandy: "
                "3 bedrooms, garden, garage, fibre Wi-Fi. Up to 6 guests and a baby. "
                "Book direct."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Hébergement à Sées, maison à deux pas de la cathédrale",
            "website_meta_description": (
                "Maison de vacances à deux pas de la cathédrale de Sées (Orne) : 3 chambres, "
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
                "Visit Alençon, 25 minutes from Sées: its famous lace and the lace "
                "museum, the Gothic basilica and the old centre. Ideas for a day "
                "out from the house."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Alençon : dentelle et vieilles rues près de Sées",
            "website_meta_description": (
                "Visiter Alençon à 25 minutes de Sées : sa dentelle réputée et son "
                "musée, la basilique gothique et le centre ancien. Idées pour une "
                "journée depuis la maison."
            ),
        },
    },
    "/le-perche": {
        "en_US": {
            "website_meta_title": "The Perche near Sées: manors, forests and small towns",
            "website_meta_description": (
                "Discover the Perche regional nature park, 45 minutes from Sées: "
                "hedged farmland, forests, manors and the small towns of "
                "Mortagne-au-Perche and Bellême."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Le Perche près de Sées : manoirs, forêts et petites villes",
            "website_meta_description": (
                "Découvrir le parc naturel régional du Perche à 45 minutes de Sées "
                ": bocage, forêts, manoirs et les petites villes de "
                "Mortagne-au-Perche et Bellême."
            ),
        },
    },
    "/mont-saint-michel": {
        "en_US": {
            "website_meta_title": "Mont-Saint-Michel from Sées: a day trip",
            "website_meta_description": (
                "Plan a day at the Mont-Saint-Michel from Sées, about two hours by "
                "car: when to leave, tides, parking, and a closer alternative if "
                "the road is too long."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Mont-Saint-Michel depuis Sées : une journée",
            "website_meta_description": (
                "Organiser une journée au Mont-Saint-Michel depuis Sées, à environ "
                "deux heures de route : heure de départ, marées, parking et une "
                "option plus proche."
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
            "website_meta_title": "What to do in Sées and around: sights and walks",
            "website_meta_description": (
                "Cathedral, museums, parks, the Normandie-Maine natural park, the "
                "Haras national du Pin and the Suisse Normande: ideas for your stay "
                "in Sées."
            ),
        },
        "fr_FR": {
            "website_meta_title": "À voir et à faire à Sées et autour : visites, balades",
            "website_meta_description": (
                "Cathédrale, musées, parcs, parc naturel Normandie-Maine, Haras "
                "national du Pin et Suisse Normande : des idées pour votre séjour à "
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
            "website_meta_title": "Book your stay in the holiday house in Sées",
            "website_meta_description": (
                "Book the holiday house in Sées directly: choose your dates, see "
                "the price and pay a 30% deposit. Up to six guests and a baby, "
                "garden and garage."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Réserver la maison de vacances à Sées en direct",
            "website_meta_description": (
                "Réservez en direct la maison de vacances à Sées : choisissez vos "
                "dates, voyez le prix et réglez un acompte de 30 %. Jusqu'à six "
                "voyageurs et un bébé."
            ),
        },
    },
    "/faq": {
        "en_US": {
            "website_meta_title": "FAQ: holiday house in Sées, rates, pets, booking",
            "website_meta_description": (
                "Capacity, rates, equipment, pets, holiday vouchers, tourist tax "
                "and how to book: answers to the usual questions about the house in "
                "Sées."
            ),
        },
        "fr_FR": {
            "website_meta_title": "FAQ de la maison à Sées : tarifs, animaux, réservation",
            "website_meta_description": (
                "Capacité, tarifs, équipements, animaux, chèques-vacances, taxe de "
                "séjour et réservation : les réponses aux questions fréquentes sur "
                "la maison à Sées."
            ),
        },
    },
    "/mentions-legales": {
        "en_US": {
            "website_meta_title": "Legal notice | Pause Normande, Sées",
            "website_meta_description": (
                "Legal notice of Pause Normande, furnished tourist accommodation in "
                "Sées: publisher, registration number, host and contact form."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Mentions légales | Pause Normande, Sées",
            "website_meta_description": (
                "Mentions légales de Pause Normande, meublé de tourisme à Sées : "
                "éditeur, numéro d'enregistrement, hébergeur et formulaire de "
                "contact."
            ),
        },
    },
    "/conditions-de-location": {
        "en_US": {
            "website_meta_title": "Rental terms: holiday house in Sées",
            "website_meta_description": (
                "Rental terms of the holiday house in Sées: booking and 30% "
                "deposit, payment of the balance, cancellation, stay rules and "
                "disputes."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Conditions de location : maison de vacances à Sées",
            "website_meta_description": (
                "Conditions de location de la maison de vacances à Sées : "
                "réservation et acompte de 30 %, solde, annulation, règles du "
                "séjour et litiges."
            ),
        },
    },
    "/confidentialite": {
        "en_US": {
            "website_meta_title": "Privacy and cookies | Pause Normande",
            "website_meta_description": (
                "How Pause Normande handles your personal data and cookies when you "
                "book or contact us: data kept, retention, your rights."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Confidentialité et cookies | Pause Normande",
            "website_meta_description": (
                "Comment Pause Normande traite vos données personnelles et les "
                "cookies lorsque vous réservez ou nous contactez : données, durée, "
                "vos droits."
            ),
        },
    },
    "/contactus": {
        "en_US": {
            "website_meta_title": "Contact Pause Normande, holiday house in Sées",
            "website_meta_description": (
                "Contact Pause Normande: ask about dates, the house or a stay "
                "dedicated to music. We reply within 24 hours through the contact "
                "form."
            ),
        },
        "fr_FR": {
            "website_meta_title": "Contact : maison de vacances Pause Normande à Sées",
            "website_meta_description": (
                "Contactez Pause Normande : dates, questions sur la maison ou "
                "séjour dédié à la musique. Nous répondons sous 24 heures grâce au "
                "formulaire de contact."
            ),
        },
    },
}
seo_translations.add_to(PAGE_META)
SOCIAL_IMAGE = "pn_website/static/src/img/hero-garden.jpg"
EXTRA_LANGUAGES = {
    "de_DE": "Deutsch",
    "nl_NL": "Nederlands",
    "it_IT": "Italiano",
    "es_ES": "Español",
    "zh_CN": "中文",
}


def set_pages_meta(env):
    """Title and description of the pages that a data file cannot update.

    The website also holds its own copy of each of them: write every page of the
    URL, in each installed language.
    """
    pages = env["website.page"].with_context(active_test=False)
    active = env["res.lang"].search([("active", "=", True)]).mapped("code")
    for url, languages in PAGE_META.items():
        found = pages.search([("url", "=", url)])
        found.write({"website_meta_og_img": "/" + SOCIAL_IMAGE})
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


def enable_extra_languages(env):
    """Offer the site in more languages, with the texts of every module."""
    for code, name in EXTRA_LANGUAGES.items():
        language = env["res.lang"]._activate_lang(code)
        language.name = name
        for website in env["website"].search([]):
            website.language_ids |= language
    modules = env["ir.module.module"].search([("state", "=", "installed")])
    modules._update_translations(list(EXTRA_LANGUAGES))
    # This module is still being installed when called from its own hook.
    env["ir.module.module"].search([("name", "=", "pn_website")])._update_translations(
        list(EXTRA_LANGUAGES), overwrite=True
    )
    translate_customer_texts(env)


BLOG_TEXTS = {
    "en_US": ("Around Sées", "Outings, visits and culture near the house"),
    "fr_FR": ("Autour de Sées", "Sorties, visites et culture près de la maison"),
    "de_DE": ("Rund um Sées", "Ausflüge, Besuche und Kultur in der Nähe des Hauses"),
    "nl_NL": ("Rond Sées", "Uitstapjes, bezoeken en cultuur dicht bij het huis"),
    "it_IT": ("Intorno a Sées", "Gite, visite e cultura vicino alla casa"),
    "es_ES": ("Alrededor de Sées", "Salidas, visitas y cultura cerca de la casa"),
    "zh_CN": ("Sées 周边", "住处附近的出游、参观与文化活动"),
}


def set_blog(env):
    """Turn the sample blog of website_blog into the blog of the rental.

    Its records belong to another module and are ``noupdate``: write them by
    code. The menu goes between the FAQ and the booking page.
    """
    blog = env.ref("website_blog.blog_blog_1", raise_if_not_found=False)
    if blog:
        active = env["res.lang"].search([("active", "=", True)]).mapped("code")
        blog.cover_properties = json.dumps(
            {
                "background-image": f"url('/{SOCIAL_IMAGE}')",
                "resize_class": "o_record_has_cover o_half_screen_height",
                "opacity": "0.4",
            }
        )
        # English first: it is the fallback of the other languages.
        for code, (name, subtitle) in BLOG_TEXTS.items():
            if code in active:
                blog.with_context(lang=code).write({"name": name, "subtitle": subtitle})
    env["website.menu"].search([("url", "=", "/blog")]).write({"sequence": 55})


def set_seo(env):
    set_pages_meta(env)
    set_social_image(env)


def post_init_hook(env):
    """French by default, six other languages, cookie notice on."""
    website = env.ref("website.default_website")
    langs = env["res.lang"].search([("code", "in", ["fr_FR", "en_US"])])
    website.language_ids = [(6, 0, langs.ids)]
    french = langs.filtered(lambda lang: lang.code == "fr_FR")
    if french:
        website.default_lang_id = french
    website.cookies_bar = True
    enable_extra_languages(env)
    set_seo(env)
    set_blog(env)
