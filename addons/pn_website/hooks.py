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
