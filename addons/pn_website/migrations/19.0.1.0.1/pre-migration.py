"""Let the module update its page templates again.

The pages were first loaded with ``noupdate="1"``, so module updates never
rewrote them. During the design phase they must follow the module: clear the
flag before the data files are reloaded.
"""


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_model_data
           SET noupdate = FALSE
         WHERE module = 'pn_website'
           AND model IN ('ir.ui.view', 'website.page')
        """
    )
