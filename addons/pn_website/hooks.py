HOME_META = {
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
}


def set_homepage_meta(env):
    """Title and description of the home page.

    The page belongs to the website module, so a data file of this module does not
    update it. The website also holds its own copy of it: write every page of the
    home URL, in each installed language.
    """
    homes = (
        env["website.page"].with_context(active_test=False).search([("url", "=", "/")])
    )
    for code, values in HOME_META.items():
        if env["res.lang"].search_count([("code", "=", code), ("active", "=", True)]):
            homes.with_context(lang=code).write(values)


def post_init_hook(env):
    """French by default and English, cookie notice on."""
    website = env.ref("website.default_website")
    langs = env["res.lang"].search([("code", "in", ["fr_FR", "en_US"])])
    website.language_ids = [(6, 0, langs.ids)]
    french = langs.filtered(lambda lang: lang.code == "fr_FR")
    if french:
        website.default_lang_id = french
    website.cookies_bar = True
    set_homepage_meta(env)
