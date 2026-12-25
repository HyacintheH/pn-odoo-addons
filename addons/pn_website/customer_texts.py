"""Texts of database records that a guest can read, in every language.

Translation files cannot do it: these records are written in French (products,
payment messages) or were edited in the interface (quote and invoice e-mails).
"""

import json

from odoo.tools import file_open

DATA = "pn_website/data/customer_texts.json"
# Written by Odoo, whose translations only need the language of the guest.
ODOO_MAILS = (
    "account.email_template_edi_credit_note",
    "sale.mail_template_sale_confirmation",
    "sale.mail_template_sale_payment_executed",
    "sale.email_template_proforma",
)
GUEST_LANG = "{{ object.partner_id.lang }}"


def _write(records, values, active):
    """Write ``{field: {lang: text}}``, English first as it is the source."""
    codes = sorted(active, key=lambda code: code != "en_US")
    for name, texts in values.items():
        # Such a field (HTML) is translated sentence by sentence: writing it in
        # a language would replace the sentence of the other languages too.
        if callable(records._fields[name].translate):
            source = texts["en_US"]
            records.with_context(lang="en_US").write({name: f"<p>{source}</p>"})
            terms = {
                code: {source: texts[code]}
                for code in codes
                if code != "en_US" and code in texts
            }
            for record in records:
                record.update_field_translations(name, terms)
        else:
            for code in codes:
                if code in texts:
                    records.with_context(lang=code).write({name: texts[code]})


def translate_customer_texts(env):
    with file_open(DATA, "r") as source:
        data = json.load(source)
    active = env["res.lang"].search([("active", "=", True)]).mapped("code")
    for xmlid, values in data["records"].items():
        record = env.ref(xmlid, raise_if_not_found=False)
        if record:
            _write(record, values, active)
            if record._name == "mail.template":
                record.lang = GUEST_LANG
    for xmlid in ODOO_MAILS:
        template = env.ref(xmlid, raise_if_not_found=False)
        if template:
            template.lang = GUEST_LANG
    if "payment.provider" in env:
        providers = env["payment.provider"].search([("code", "=", "stripe")])
        if providers:
            _write(providers, data["provider"], active)
    companies = env["res.company"].search([])
    _write(companies, {"invoice_terms": data["terms"]}, active)
