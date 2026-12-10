"""Recent WhatsApp turns for the person or agent composing a reply."""

from playwright.sync_api import TimeoutError

from . import history, reader, session

GUIDANCE = (
    "Continue the conversation in the group's language and tone. If you just wrote to the same person, "
    "skip their name and greeting. Go straight to the point, or use a transition that fits, such as "
    "“también” for a related update or “oye, otra cosa” for a new topic. Vary it naturally. "
    "Answer the latest reply first. If your question is still unanswered and you have nothing new, wait."
)


def recent(group, profile=None, headed=False):
    with session.chat_page(group, profile, headless=not headed) as page:
        try:
            page.locator('#main [role="row"]').first.wait_for(state="attached", timeout=15_000)
        except TimeoutError:
            return {"messages": [], "guidance": GUIDANCE}
        page.evaluate(history.SCROLL_TO_LATEST_JS)
        page.wait_for_timeout(900)
        page.evaluate(reader.EXPAND_JS)
        page.wait_for_timeout(400)
        rows = page.evaluate(reader.ROWS_JS)

    messages = []
    for row in rows:
        parsed = reader.parse_rows([row])
        if parsed:
            sender, text = parsed[0].sender, parsed[0].text
        elif row["id"]:
            # Some attachments have no parseable text header.
            sender, text = "", "\n".join(row["lines"])
        else:
            continue
        messages.append({"outgoing": row["out"], "sender": sender, "text": text or "[attachment]"})
    return {"messages": messages[-5:], "guidance": GUIDANCE}
