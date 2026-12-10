from contextlib import nullcontext
from unittest.mock import Mock

from wa import cli, context, request


def test_project_adapter_returns_last_five_in_chat_order(monkeypatch):
    rows = [
        {
            "id": str(i),
            "pre": "[9:00 AM, 12/10/2026] Sam: ",
            "text": f"Message {i}",
            "image": False,
            "document": False,
            "lines": [],
            "out": i in (3, 4),
        }
        for i in range(6)
    ]
    rows.insert(4, {**rows[0], "id": "", "pre": "", "text": "", "lines": ["Today"]})
    page = Mock()
    page.evaluate.side_effect = [None, 0, rows]
    open_chat = Mock(return_value=nullcontext(page))
    monkeypatch.setattr(context.session, "chat_page", open_chat)

    result = request.dispatch({"operation": "context", "group": "Test"})
    open_chat.assert_called_once_with("Test", None, headless=True)
    assert [row["text"] for row in result["messages"]] == [f"Message {i}" for i in range(1, 6)]
    assert [row["outgoing"] for row in result["messages"]] == [False, False, True, True, False]
    assert result["guidance"] == context.GUIDANCE


def test_empty_cli_context(monkeypatch, capsys):
    page = Mock()
    page.locator.return_value.first.wait_for.side_effect = context.TimeoutError("empty chat")
    monkeypatch.setattr(context.session, "chat_page", lambda *a, **kw: nullcontext(page))
    assert cli.main(["context", "--chat", "Test"]) == 0
    output = capsys.readouterr()
    assert "No recent messages visible" in output.out
    assert "unanswered" in output.err
