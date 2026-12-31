"""Apple Mail bridge using JXA — read-only inbox/search (UNTRUSTED wrapped) + draft-only compose.

Security invariant: NEVER auto-sends emails. `create_draft` only opens a visible draft in Mail.app.
"""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_jxa
from apple_life_mcp.security import wrap_untrusted_mail

_JXA_MAIL_UNREAD = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const limit = Math.max(1, Math.min(Number(payload.limit || 15), 100));
    const mailboxName = (payload.mailbox || "INBOX").trim();
    const mailboxLower = mailboxName.toLowerCase();

    const app = Application("Mail");
    const out = [];

    function collectFromMailbox(mb, accountName) {
        if (out.length >= limit) return;
        try {
            const unread = mb.messages.whose({ readStatus: false })();
            for (let i = 0; i < unread.length && out.length < limit; i++) {
                const m = unread[i];
                let snippet = "";
                try { snippet = String(m.content() || "").slice(0, 600); } catch (e) {}
                const dt = m.dateReceived();
                out.push({
                    id: String(m.id()),
                    mailbox: String(mb.name()),
                    account: accountName,
                    subject: String(m.subject() || "(No Subject)"),
                    sender: String(m.sender() || ""),
                    date_received: dt ? new Date(dt).toISOString() : "",
                    read: false,
                    snippet: snippet,
                });
            }
        } catch (err) {
            // Skip unreadable mailboxes
        }
    }

    if (mailboxLower === "inbox") {
        collectFromMailbox(app.inbox, "All Accounts");
    } else {
        const accounts = app.accounts();
        for (let a = 0; a < accounts.length && out.length < limit; a++) {
            const acc = accounts[a];
            const accName = String(acc.name());
            try {
                const mbs = acc.mailboxes();
                for (let b = 0; b < mbs.length && out.length < limit; b++) {
                    if (String(mbs[b].name()).toLowerCase() === mailboxLower) {
                        collectFromMailbox(mbs[b], accName);
                    }
                }
            } catch (e) {}
        }
    }

    out.sort((a, b) => (b.date_received || "").localeCompare(a.date_received || ""));
    return JSON.stringify(out.slice(0, limit));
}
"""

_JXA_MAIL_SEARCH = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const query = payload.query.trim().toLowerCase();
    const limit = Math.max(1, Math.min(Number(payload.limit || 15), 100));

    const app = Application("Mail");
    const out = [];

    // Search unified inbox first (bounded to most recent 250 messages for responsiveness)
    const mb = app.inbox;
    const msgs = mb.messages();
    const scanCap = Math.min(msgs.length, 250);

    for (let i = 0; i < scanCap && out.length < limit; i++) {
        const m = msgs[i];
        try {
            const subject = String(m.subject() || "");
            const sender = String(m.sender() || "");
            let matched = subject.toLowerCase().includes(query) || sender.toLowerCase().includes(query);
            let snippet = "";

            if (!matched) {
                try {
                    const content = String(m.content() || "");
                    if (content.toLowerCase().includes(query)) {
                        matched = true;
                        snippet = content.slice(0, 600);
                    }
                } catch (e) {}
            } else {
                try { snippet = String(m.content() || "").slice(0, 600); } catch (e) {}
            }

            if (matched) {
                const dt = m.dateReceived();
                out.push({
                    id: String(m.id()),
                    mailbox: String(mb.name()),
                    account: "INBOX",
                    subject: subject || "(No Subject)",
                    sender: sender,
                    date_received: dt ? new Date(dt).toISOString() : "",
                    read: Boolean(m.readStatus()),
                    snippet: snippet,
                });
            }
        } catch (err) {
            // Skip unreadable message
        }
    }

    return JSON.stringify(out);
}
"""

_JXA_MAIL_UNREAD_COUNT = r"""
function run(argv) {
    const app = Application("Mail");
    const count = Number(app.inbox.unreadCount());
    return JSON.stringify({ unread_count: count });
}
"""

_JXA_MAIL_CREATE_DRAFT = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const app = Application("Mail");

    // Draft-only: visible: true, NEVER calls msg.send()
    const msg = app.OutgoingMessage({
        subject: payload.subject,
        content: payload.body,
        visible: true,
    });
    app.outgoingMessages.push(msg);

    const recipients = payload.to_list || [];
    for (let i = 0; i < recipients.length; i++) {
        const rec = app.ToRecipient({ address: recipients[i] });
        msg.toRecipients.push(rec);
    }

    return JSON.stringify({
        draft_created: true,
        sent: false,
        to: recipients,
        subject: payload.subject,
        note: "Draft opened in Apple Mail. Review and send manually—apple-life-mcp never auto-sends email.",
    });
}
"""


def list_unread(*, limit: int = 15, mailbox: str = "INBOX") -> dict[str, Any]:
    raw = run_jxa(
        _JXA_MAIL_UNREAD,
        {"limit": max(1, min(int(limit), 100)), "mailbox": mailbox.strip() or "INBOX"},
        app_name="Mail",
        timeout=30,
    )
    return wrap_untrusted_mail(list(raw or []), mailbox=mailbox.strip() or "INBOX")


def search_mail(*, query: str, limit: int = 15) -> dict[str, Any]:
    clean_query = query.strip()
    if not clean_query:
        raise ValueError("Search query cannot be empty.")

    raw = run_jxa(
        _JXA_MAIL_SEARCH,
        {"query": clean_query, "limit": max(1, min(int(limit), 100))},
        app_name="Mail",
        timeout=35,
    )
    return wrap_untrusted_mail(list(raw or []), mailbox="INBOX", query=clean_query)


def get_unread_count() -> int:
    raw = run_jxa(_JXA_MAIL_UNREAD_COUNT, app_name="Mail", timeout=15)
    if isinstance(raw, dict):
        return int(raw.get("unread_count", 0))
    return 0


def create_draft(*, to: str, subject: str, body: str) -> dict[str, Any]:
    recipients = [addr.strip() for addr in to.split(",") if addr.strip()]
    if not recipients:
        raise ValueError("Recipient 'to' cannot be empty.")
    clean_subject = subject.strip()
    if not clean_subject:
        raise ValueError("Subject cannot be empty.")

    result = run_jxa(
        _JXA_MAIL_CREATE_DRAFT,
        {
            "to_list": recipients,
            "subject": clean_subject,
            "body": body,
        },
        app_name="Mail",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Mail did not return draft creation confirmation.")
    return result
