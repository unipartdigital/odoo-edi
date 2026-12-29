"""Mail threads"""

from odoo import models


class MailThread(models.AbstractModel):
    """Mail threads

    Disable mail thread posting whenever the context parameter
    ``tracking_disable`` is set.
    """

    _inherit = "mail.thread"

    def message_post(self, *args, **kwargs):
        """Post message"""
        if self.env.context.get("tracking_disable"):
            return self.env["mail.message"]
        return super().message_post(*args, **kwargs)

    def message_post_with_source(self, *args, **kwargs):
        """Post message using a view or a template"""
        if self.env.context.get("tracking_disable"):
            return self.env["mail.message"]
        return super().message_post_with_source(*args, **kwargs)

    def _get_message_create_valid_field_names(self):
        """Allow posting messages with EDI attachment audit logs"""
        return super()._get_message_create_valid_field_names() | {"edi_attachment_audit_ids"}
