"""EDI partner tests"""

from unittest.mock import patch
from ..models.edi_record import EdiLookupRelationship
from .common import EdiCase


class TestPartner(EdiCase):
    """EDI partner tests"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        EdiDocumentType = cls.env["edi.document.type"]
        IrModel = cls.env["ir.model"]

        cls.rec_type_partner = cls.env.ref("edi.partner_record_type")

        cls.doc_type_partner = EdiDocumentType.create(
            {
                "name": "Dummy partner document",
                "model_id": IrModel._get_id("edi.partner.document"),
                "rec_type_ids": [(6, 0, [cls.rec_type_partner.id])],
            }
        )

    def test_partner(self):
        """Test partner document with dummy input attachment"""
        EdiDocument = self.env["edi.document"]
        doc = EdiDocument.create(
            {
                "name": "Dummy partner test",
                "doc_type_id": self.doc_type_partner.id,
            }
        )
        self.create_input_attachment(doc, "dummy.txt")
        doc.action_execute()

    def _create_doc(self, vlist):
        """Create and prepare a document with the given partner record values"""
        doc = self.env["edi.document"].create(
            {"name": "Partners", "doc_type_id": self.doc_type_partner.id}
        )
        self.create_input_attachment(doc, "dummy.txt")
        with patch.object(
            type(self.env["edi.partner.document"]),
            "partner_record_values",
            autospec=True,
            side_effect=lambda _self, _data: [dict(vals) for vals in vlist],
        ):
            self.assertTrue(doc.action_prepare())
        # Commits clear the cache, but tests do not commit
        self.env.invalidate_all()
        return doc

    def test_synchronize(self):
        """Test partners are created and updated, and unchanged and duplicate ones elided"""
        Partner = self.env["res.partner"]
        same = Partner.create({"ref": "SAME", "name": "Same"})
        changed = Partner.create({"ref": "CHANGED", "name": "Before"})
        doc = self._create_doc(
            [
                {"name": "SAME", "full_name": "Same"},
                {"name": "CHANGED", "full_name": "After"},
                {"name": "NEW", "full_name": "New"},
                {"name": "NEW", "full_name": "New"},
            ]
        )
        self.assertEqual(doc.partner_ids.mapped("name"), ["CHANGED", "NEW"])
        self.assertTrue(doc.action_execute())
        self.assertEqual(same.name, "Same")
        self.assertEqual(changed.name, "After")
        new = Partner.search([("ref", "=", "NEW")])
        self.assertEqual(new.name, "New")
        self.assertEqual(doc.partner_ids.mapped("partner_id"), changed | new)

    def test_lookup_relationships(self):
        """Test targets of lookup keys are filled in, and unknown keys reported"""
        PartnerRecord = self.env["edi.partner.record"]
        known = self.env["res.partner"].create({"ref": "OTHER", "name": "Known"})
        relates = [EdiLookupRelationship("full_name", "partner_id", "name")]
        with patch.object(type(PartnerRecord), "_edi_relates", relates):
            doc = self._create_doc(
                [
                    {"name": "KNOWN", "full_name": "Known"},
                    {"name": "UNKNOWN", "full_name": "Unknown"},
                ]
            )
            self.assertEqual(
                [(x.name, x.partner_id) for x in doc.partner_ids],
                [("KNOWN", known), ("UNKNOWN", self.env["res.partner"])],
            )
            with self.assertRaisesIssue(doc):
                self.assertFalse(doc.action_execute())

    def test_partner_records_are_not_contacts(self):
        """Test EDI partner records are not taken for the contacts of the document"""
        doc = self._create_doc([{"name": "NEW", "full_name": "New"}])
        self.assertTrue(doc.partner_ids)
        self.assertFalse(doc._mail_get_partners()[doc.id])
        self.assertFalse(doc._message_get_suggested_recipients())
