import { Message } from "@mail/core/common/message_model";
import { fields, Record } from "@mail/model/export";

import { patch } from "@web/core/utils/patch";

/** Audit information of an attachment processed by EDI */
export class EdiAttachmentAudit extends Record {
    static _name = "edi.attachment.audit";

    /** @type {number} */
    id;
    /** @type {string} */
    name;
    /** @type {number} */
    file_size;
    /** @type {string} */
    checksum;
}

EdiAttachmentAudit.register();

patch(Message.prototype, {
    setup() {
        super.setup(...arguments);
        this.edi_attachment_audit_ids = fields.Many("edi.attachment.audit");
    },
});
