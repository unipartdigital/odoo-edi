from odoo import api, models
from odoo.exceptions import ValidationError
from odoo.tools.translate import _

import fnmatch

EDI_DOC_MODEL = "edi.document"
EDI_DOC_FIELDS = {"input_ids", "output_ids"}


class IrAttachment(models.Model):

    _inherit = "ir.attachment"
    
    @api.model
    def init(self):
        super().init()
        self.env.cr.execute("""
            CREATE INDEX IF NOT EXISTS idx_ir_attachment_lookup
            ON ir_attachment (name, res_model, res_field, file_size)
            WHERE res_id IS NOT NULL
        """)

    def _is_edi_access_allowed(self):
        """
        Return True when the user is accessing input/outputs of EDI Documents and has access
        to EDI Documents

        The context tells which attachments are being created. It comes from the client, so
        it must not decide on the access to existing attachments.
        """
        if not self.env.user.has_group("edi.group_edi_document_type_view"):
            return False
        if not self:
            return (
                self.env.context.get("default_res_model") == EDI_DOC_MODEL
                and self.env.context.get("default_res_field") in EDI_DOC_FIELDS
            )
        return all(
            attachment.res_model == EDI_DOC_MODEL and attachment.res_field in EDI_DOC_FIELDS
            for attachment in self.sudo()
        )

    def _compute_res_access(self, operation):
        """
        Extend to allow access to EDI Document attachments when the user is accessing
        input/outputs, so long as the user has access to EDI Documents
        """
        super()._compute_res_access(operation)
        if self.env.user.has_group("edi.group_edi_document_type_view"):
            for attachment in self:
                if (
                    attachment.res_model == EDI_DOC_MODEL
                    and attachment.res_field in EDI_DOC_FIELDS
                ):
                    attachment[f"res_access_{operation}"] = True

    def _inaccessible_comodel_records(self, model_and_ids, operation):
        """
        Extend to bypass the check of the EDI Document when the user is creating or changing
        input/outputs, so long as the user has access to EDI Documents
        """
        if (
            not self.env.su
            and model_and_ids.get(EDI_DOC_MODEL)
            and self._is_edi_access_allowed()
        ):
            model_and_ids = {
                model: ids for model, ids in model_and_ids.items() if model != EDI_DOC_MODEL
            }
        return super()._inaccessible_comodel_records(model_and_ids, operation)

    @api.constrains("res_model")
    def check_filename(self):
        """Validates attachment filename against the format defined in 'glob'"""
        EdiDocument = self.env["edi.document"]
        EdiGatewayPath = self.env["edi.gateway.path"]
        edi_document_attachments = self.filtered(lambda a: a.res_model == "edi.document")
        for attachment in edi_document_attachments:
            doc = EdiDocument.browse(attachment.res_id)
            if doc.doc_type_id.enforce_filename:
                recs = EdiGatewayPath.search([("doc_type_ids", "=", doc.doc_type_id.id)])
                if recs:
                    globs = recs.mapped("glob")
                    for input_file in doc.input_ids:
                        passed = bool(
                            any(fnmatch.fnmatch(input_file.display_name, glob) for glob in globs)
                        )
                        if not passed:
                            raise ValidationError(_("Invalid filename when trying to attach."))
