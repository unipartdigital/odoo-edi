"""EDI partner records"""

from odoo import api, fields, models


class EdiDocument(models.Model):
    """Extend ``edi.document`` to include EDI partner records"""

    _inherit = "edi.document"

    partner_ids = fields.One2many("edi.partner.record", "doc_id", string="Partners")

    def _mail_get_partner_fields(self, introspect_fields=False):
        """Documents have no contacts

        Odoo takes any field called ``partner_ids`` for contacts, but here
        it holds EDI partner records.
        """
        return []


class EdiPartnerRecord(models.Model):
    """EDI partner record

    This is the base model for EDI partner records.  Each row
    represents a partner that will be created or updated when the
    document is executed.

    The fields within each record represent the fields within the
    source document, which may not exactly correspond to fields of the
    ``res.partner`` model.  For example: the source document may
    define an address as a multiline text field, whereas the
    ``res.partner`` model has separate ``street``, ``street2``, and
    ``city`` fields.

    Derived models should implement :meth:`~.target_values`.
    """

    _name = "edi.partner.record"
    _inherit = "edi.record.sync.active"
    _description = "Partner"

    _edi_sync_target = "partner_id"
    _edi_sync_via = "ref"

    BATCH_CREATE = 100
    """Batch size for creating new records"""

    name = fields.Char(string="Internal Reference")
    partner_id = fields.Many2one(
        "res.partner", string="Partner", required=False, readonly=True, index=True, bypass_search_access=True
    )
    full_name = fields.Char(string="Name", required=True, readonly=True, default="Anonymous")

    @api.model
    def target_values(self, record_vals):
        """Construct ``res.partner`` field value dictionary"""
        partner_vals = super().target_values(record_vals)
        if "full_name" in record_vals:
            partner_vals["name"] = record_vals["full_name"]
        return partner_vals

    def execute(self):
        """Execute records"""
        super(EdiPartnerRecord, self.with_context(recompute=True)).execute()
