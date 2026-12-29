"""EDI tests"""

from contextlib import contextmanager
from datetime import datetime
import pathlib
import sys
from unittest.mock import patch
from psycopg2 import DatabaseError
from odoo.exceptions import UserError
from odoo.modules.module import get_resource_from_path
from odoo.tools import mute_logger
from odoo.tools.misc import file_path
from odoo.tests import common, tagged


class EdiTestFile(pathlib.PurePosixPath):
    """An EDI test file

    A test file accessible via the ``self.files`` attribute of any EDI
    test case.  These are files present within the source tree that
    are available for use by unit tests.

    Functions that accept test files as parameters will generally
    accept either a plain string or an ``EdiTestFile`` object.  Use an
    ``EdiTestFile`` object when additional metadata (e.g. the required
    file age) must be provided.
    """

    def __init__(self, *args, age=None):
        super().__init__(*args)
        self.age = age

    @property
    def mtime(self):
        """File modification time"""
        now = datetime.now()
        return now if self.age is None else now - self.age


@tagged("post_install", "-at_install")
class EdiCase(common.TransactionCase):
    """Base test case for EDI models"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Patching the cursor in order not to commit if in code there are cr.commit()
        patcher = patch("odoo.sql_db.Cursor.commit", autospec=False, return_value=None)
        patcher.start()
        cls.addClassCleanup(patcher.stop)
        # Odoo 20 forbids commits on the cursor of the test, so patch that one as well
        cr_patcher = patch.object(cls.cr, "commit", return_value=None)
        cr_patcher.start()
        cls.addClassCleanup(cr_patcher.stop)
        cls.doc_type_unknown = cls.env.ref("edi.document_type_unknown")

        # Locate test file directory corresponding to the class (which
        # may be a derived class in a different module).
        cls._set_test_file_directory("files")

        # Delete any document types corresponding to non-existent
        # models, to avoid failures in edi.document.type.autocreate()
        EdiDocumentType = cls.env["edi.document.type"]
        EdiDocumentType.search([]).filtered(lambda x: x.model_id.model not in cls.env).unlink()

    @classmethod
    def create_attachment(cls, *filenames):
        """Create attachment(s)"""
        IrAttachment = cls.env["ir.attachment"]
        attachments = IrAttachment.browse()
        for filename in filenames:
            path = cls.files.joinpath(filename)
            attachments += IrAttachment.create(
                {
                    "name": path.name,
                    "name": path.name,
                    "raw": path.read_bytes(),
                }
            )
        return attachments

    @classmethod
    def create_input_attachment(cls, doc, *filenames):
        """Create input attachment(s)"""
        attachments = cls.create_attachment(*filenames)
        attachments.write(
            {
                "res_model": "edi.document",
                "res_field": "input_ids",
                "res_id": doc.id,
            }
        )
        return attachments

    @classmethod
    def create_document(cls, doc_type):
        """Create document"""
        EdiDocument = cls.env["edi.document"]
        doc = EdiDocument.create(
            {
                "doc_type_id": doc_type.id,
            }
        )
        return doc

    @classmethod
    def create_input_document(cls, doc_type, *filenames):
        """Create input document with attachment(s)"""
        doc = cls.create_document(doc_type)
        cls.create_input_attachment(doc, *filenames)
        return doc

    @classmethod
    def create_output_attachment(cls, doc, *filenames):
        """Create output attachment(s)"""
        attachments = cls.create_attachment(*filenames)
        attachments.write(
            {
                "res_model": "edi.document",
                "res_field": "output_ids",
                "res_id": doc.id,
            }
        )
        return attachments

    @classmethod
    def autoexec(cls, *filenames):
        """Autocreate and execute input document(s) from attachment(s)"""
        EdiDocumentType = cls.env["edi.document.type"]
        attachments = cls.create_attachment(*filenames)
        docs = EdiDocumentType.autocreate(attachments)
        for doc in docs:
            doc.action_execute()
        return docs

    def assertAttachment(self, attachment, filename=None, pattern=None, decode=bytes.decode):
        """Assert that attachment filename and content is as expected"""
        if filename is None:
            filename = attachment.name
        data = self.files.joinpath(filename).read_bytes()
        if pattern is None:
            self.assertEqual(attachment.name, filename)
        else:
            self.assertRegex(attachment.name, pattern)
        try:
            maxDiff = self.maxDiff
            self.maxDiff = None
            self.assertEqual(decode(attachment.raw.content), decode(data))
        finally:
            self.maxDiff = maxDiff

    def assertBinaryAttachment(self, attachment, filename=None, pattern=None):
        """Assert that attachment filename and content is as expected"""
        self.assertAttachment(attachment, filename=filename, pattern=pattern, decode=lambda x: x)

    @contextmanager
    def assertRaisesIssue(self, entity, exception=UserError):
        """Assert that an issue is raised on the specified entity"""
        EdiIssues = self.env["edi.issues"]
        old_issue_ids = entity.issue_ids
        mute = ["odoo.addons.edi.models.edi_issues"]
        if issubclass(exception, DatabaseError):
            mute.append("odoo.sql_db")
        with mute_logger(*mute), patch.object(
            EdiIssues.__class__,
            "raise_issue",
            autospec=True,
            side_effect=EdiIssues.__class__.raise_issue,
        ) as mock_raise_issue:
            yield
        new_issue_ids = entity.issue_ids - old_issue_ids

        # Fail if no issue was ever raised
        self.assertTrue(mock_raise_issue.called)

        # Retrieve all exceptions passed to raise_issue(), and
        # identify the one that we wish to blame for any test
        # failures.  If any unexpected exceptions occurred then we
        # blame the first of those; otherwise we arbitrarily blame the
        # first exception.  This is something of a heuristic, but
        # should handle most cases correctly.
        errors = [err for ((_self, _fmt, err), _kwargs) in mock_raise_issue.call_args_list]
        scapegoat = sorted(errors, key=lambda x: isinstance(x, exception))[0]

        # Fail if more than one issue was raised, or if an unexpected
        # issue was raised.
        try:
            self.assertEqual(len(new_issue_ids), 1)
            self.assertEqual(len(errors), 1)
            self.assertIsInstance(errors[0], exception)
        except AssertionError as assertion:
            raise assertion from scapegoat

        # Delete the raised issue
        new_issue_ids.unlink()

    @classmethod
    def _set_test_file_directory(cls, path):
        """
        Setup a new test file directory.
        :param path str: Path to new test file directory
        """
        module_file = sys.modules[cls.__module__].__file__
        module = get_resource_from_path(module_file)[0]
        try:
            cls.files = pathlib.Path(file_path(f"{module}/tests/{path}"))
        except FileNotFoundError:
            pass

    @classmethod
    @contextmanager
    def _temporary_test_file_directory(cls, path):
        """Temporarily change path for test files."""
        files = cls.files
        try:
            cls._set_test_file_directory(path)
            yield
        finally:
            cls._set_test_file_directory(files)


