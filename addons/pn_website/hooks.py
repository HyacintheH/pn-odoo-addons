def post_init_hook(env):
    """French by default and English, cookie notice on."""
    website = env.ref("website.default_website")
    langs = env["res.lang"].search([("code", "in", ["fr_FR", "en_US"])])
    website.language_ids = [(6, 0, langs.ids)]
    french = langs.filtered(lambda lang: lang.code == "fr_FR")
    if french:
        website.default_lang_id = french
    website.cookies_bar = True
