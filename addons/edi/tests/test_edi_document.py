"""EDI document tests"""

from unittest.mock import patch
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import new_test_user
from .common import EdiCase


class TestEdiDocument(EdiCase):
    """EDI document tests"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        EdiDocumentType = cls.env["edi.document.type"]
        EdiDocument = cls.env["edi.document"]
        IrModel = cls.env["ir.model"]

        # Create document type
        cls.doc_type = EdiDocumentType.create(
            {
                "name": "Test EDI document",
                "model_id": IrModel._get_id("edi.document.model"),
            }
        )

        # Create document
        cls.doc = EdiDocument.create(
            {
                "name": "ToDo list",
                "doc_type_id": cls.doc_type.id,
                "state": "draft",
            }
        )

    def test_prepare_document(self):
        """Test action prepare"""
        self.assertTrue(self.doc.action_prepare())

    def test_prepare_unknown_document(self):
        """Test action prepare unknown document"""
        self.doc.doc_type_id = self.doc_type_unknown
        with self.assertRaisesIssue(self.doc):
            self.doc.action_prepare()

    def test_unprepare_document(self):
        """Test action unprepare"""
        self.assertTrue(self.doc.action_prepare())
        self.assertTrue(self.doc.action_unprepare())

    def test_execute_document(self):
        """Test action execute"""
        self.assertTrue(self.doc.action_execute())

    def test_unprepare_executed_document(self):
        """Test action unprepare of an executed document"""
        self.assertTrue(self.doc.action_execute())
        with self.assertRaises(UserError):
            self.doc.action_unprepare()

    def test_execute_executed_document(self):
        """Test action execute of an executed document"""
        self.assertTrue(self.doc.action_execute())
        with self.assertRaises(UserError):
            self.doc.action_execute()

    def test_cancel_prepared_document(self):
        """Test action cancel of a prepared document"""
        self.assertTrue(self.doc.action_prepare())
        self.assertTrue(self.doc.action_cancel())

    def test_cancel_executed_document(self):
        """Test action cancel of an executed document"""
        self.assertTrue(self.doc.action_execute())
        with self.assertRaises(UserError):
            self.doc.action_cancel()

    def test_prepare_executed_document(self):
        """Test action prepare of an executed document"""
        self.assertTrue(self.doc.action_execute())
        with self.assertRaises(UserError):
            self.doc.action_prepare()

    def test_action_view_inputs(self):
        """Test action view inputs"""
        Attachment = self.env["ir.attachment"]
        action = self.doc.action_view_inputs()
        self.assertEqual(len(Attachment.search(action["domain"])), 0)
        attachment = Attachment.with_context(action["context"]).create(
            {
                "name": "Test context input attachments",
            }
        )
        self.assertIn(attachment, self.doc.input_ids)
        self.assertEqual(len(Attachment.search(action["domain"])), 1)

    def test_action_view_outputs(self):
        """Test action view outputs"""
        Attachment = self.env["ir.attachment"]
        action = self.doc.action_view_outputs()
        self.assertEqual(len(Attachment.search(action["domain"])), 0)
        attachment = Attachment.with_context(action["context"]).create(
            {
                "name": "Test context output attachments",
            }
        )
        self.assertIn(attachment, self.doc.output_ids)
        self.assertEqual(len(Attachment.search(action["domain"])), 1)

    def test_copy_document_one_attachment(self):
        """Test copy a document with one input attachment"""
        save = self.create_input_attachment(self.doc, "save_world.txt")
        self.assertIn(save, self.doc.input_ids)
        doc2 = self.doc.copy()
        self.assertEqual(len(doc2.input_ids), 1)
        self.assertAttachment(doc2.input_ids[0], "save_world.txt")

    def test_copy_document_two_attachments(self):
        """Test copy a document with two input attachments"""
        save = self.create_input_attachment(self.doc, "save_world.txt")
        destroy = self.create_input_attachment(self.doc, "destroy_world.txt")
        self.assertIn(save, self.doc.input_ids)
        self.assertIn(destroy, self.doc.input_ids)
        doc2 = self.doc.copy()
        self.assertEqual(len(doc2.input_ids), 2)
        for attachment in doc2.input_ids:
            self.assertAttachment(attachment)

    def test_adapter_method(self):
        """Test adapter methods are found by file extension"""
        DocModel = self.env["edi.document.model"]
        self.assertEqual(
            DocModel.adapter_method("no_record", "test.VALUES"), DocModel.no_record_values
        )

    def test_adapter_method_no_extension(self):
        """Test adapter method for files without an extension"""
        DocModel = self.env["edi.document.model"]
        self.assertEqual(
            DocModel.adapter_method("no_record", "TEST", default="no_record_values"),
            DocModel.no_record_values,
        )
        with self.assertRaisesRegex(ValidationError, "has no extension"):
            DocModel.adapter_method("no_record", "TEST")
        # A default method that does not exist is also reported as no extension
        with self.assertRaisesRegex(ValidationError, "File TEST has no extension"):
            DocModel.adapter_method("no_record", "TEST", default="no_record_missing")
        # A trailing dot is no extension
        with self.assertRaisesRegex(ValidationError, "has no extension"):
            DocModel.adapter_method("no_record", "TEST.")

    def test_adapter_method_unsupported(self):
        """Test unsupported file extensions are rejected"""
        DocModel = self.env["edi.document.model"]
        with self.assertRaisesRegex(ValidationError, "not supported"):
            DocModel.adapter_method("no_record", "test.txt")
        # Extensions cannot select other methods that share the prefix
        with self.assertRaisesRegex(ValidationError, "not supported"):
            DocModel.adapter_method("no", "test.record_values")

    def test_autoemit(self):
        """Test documents are created with the given values and executed"""
        doc_types = self.doc_type_unknown | self.env.ref("edi.raw_document_type")
        with patch.object(
            type(self.env["edi.document"]), "action_execute", autospec=True
        ) as mock_execute:
            docs = doc_types.autoemit({"note": "Emitted", "doc_type_id": False})
            self.assertEqual(docs.mapped("doc_type_id"), doc_types)
            self.assertEqual(docs.mapped("note"), ["Emitted", "Emitted"])
            self.assertEqual(mock_execute.call_count, 2)
            self.assertFalse(self.doc_type_unknown.autoemit().note)

    def test_check_headings(self):
        """Test the headings of a file are checked against the expected ones"""
        DocModel = self.env["edi.document.model"]
        DocModel.check_headings(["b", "a"], ["a", "b"])
        DocModel.check_headings(["a", "c"], ["a"], optional=["c", "d"])
        DocModel.check_headings(["a", "z"], ["a"], allow_extra=True)
        with self.assertRaisesRegex(UserError, "^Missing headings: 'a', 'b'$"):
            DocModel.check_headings(None, ["b", "a"])
        with self.assertRaisesRegex(UserError, "^Unexpected headings: 'z'$"):
            DocModel.check_headings(["a", "z"], ["a"], optional=["c"])
        with self.assertRaisesRegex(UserError, "^Duplicated headings: 'a'$"):
            DocModel.check_headings(["a", "a"], ["a"])
        with self.assertRaisesRegex(UserError, "Missing headings: 'b'\nUnexpected headings: 'z'"):
            DocModel.check_headings(["a", "z"], ["a", "b"])

    def test_copy_multiple_documents(self):
        """Test copy several documents at once, each with its own input attachments"""
        docs = self.doc | self.doc.copy()
        for doc, name in zip(docs, ("save_world.txt", "destroy_world.txt")):
            self.create_input_attachment(doc, name)
        copies = docs.copy()
        self.assertEqual(
            [doc.input_ids.mapped("name") for doc in copies],
            [["save_world.txt"], ["destroy_world.txt"]],
        )

    def test_no_messages_without_tracking(self):
        """Test posting messages without tracking gives no message"""
        doc = self.doc.with_context(tracking_disable=True)
        no_message = self.env["mail.message"]
        self.assertEqual(doc.message_post(body="Test"), no_message)
        self.assertEqual(
            doc.message_post_with_source("mail.message_activity_done"), no_message
        )

    def test_attachment_access(self):
        """Test users that see document types can only access document inputs and outputs"""
        user = new_test_user(
            self.env, "type_viewer", groups="base.group_user,edi.group_edi_document_type_view"
        )
        # The context comes from the client, and must not give any access
        context = {"default_res_model": "edi.document", "default_res_field": "input_ids"}
        input_attachment = self.create_input_attachment(self.doc, "save_world.txt")
        chatter_attachment = self.env["ir.attachment"].create(
            {"name": "chatter.txt", "raw": b"x", "res_model": "edi.document", "res_id": self.doc.id}
        )
        for ctx in ({}, context):
            with self.subTest(context=ctx):
                Attachment = self.env["ir.attachment"].with_user(user).with_context(**ctx)
                self.assertTrue(Attachment.browse(input_attachment.id).has_access("read"))
                for operation in ("read", "write", "unlink"):
                    self.assertFalse(
                        Attachment.browse(chatter_attachment.id).has_access(operation)
                    )
