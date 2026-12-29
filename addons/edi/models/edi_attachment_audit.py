"""EDI attachment audit log"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class Message(models.Model):
    """Extend ``mail.message`` to include EDI attachment audit logs"""

    _inherit = "mail.message"

    edi_attachment_audit_ids = fields.One2many("edi.attachment.audit", "mail_message_id")

    def _store_extra_fields(self, res, *, format_reply):
        """Add attachment audit information to mail messages"""
        super()._store_extra_fields(res, format_reply=format_reply)
        res.many(
            "edi_attachment_audit_ids",
            ["name", "file_size", "checksum"],
            predicate=lambda msg: msg.edi_attachment_audit_ids,
        )


class EdiAttachmentAudit(models.Model):
    """EDI attachment audit log"""

    _name = "edi.attachment.audit"
    _description = "EDI Attachment Audit"

    # Associated record
    mail_message_id = fields.Many2one(
        "mail.message",
        string="Message",
        required=True,
        index=True,
        readonly=True,
        ondelete="cascade",
    )

    # Audit information
    attachment_id = fields.Many2one(
        "ir.attachment", string="Attachment", index=True, readonly=True, ondelete="set null"
    )
    name = fields.Char(string="File Name", readonly=True)
    file_size = fields.Integer(string="File Size", readonly=True)
    checksum = fields.Char(string="Checksum", readonly=True)

    @api.model
    def audit_attachments(self, thread, attachments, **kwargs):
        """Create audit log of attachments"""
        if attachments:
            audit_values = [
                (
                    0,
                    0,
                    {
                        "attachment_id": x.id,
                        "name": x.name,
                        "file_size": x.file_size,
                        "checksum": x.checksum,
                    },
                )
                for x in attachments.sorted("id", reverse=True)
            ]
            thread.message_post(
                attachment_ids=[x.id for x in attachments],
                edi_attachment_audit_ids=audit_values,
                **kwargs,
            )
