from pathlib import Path
from types import SimpleNamespace

from wa import downloads


def test_uncached_document_in_shared_chrome(tmp_path, monkeypatch):
    name = "Informe (revisión).md"
    handlers = {}
    behaviors = []
    clicks = []
    ticks = iter(range(200))
    monkeypatch.setattr(downloads.time, "monotonic", lambda: next(ticks))

    def send(method, params=None):
        if method == "Page.getFrameTree":
            return {"frameTree": {"frame": {"id": "chat-tab"}}}
        if method == "Target.getTargetInfo":
            return {"targetInfo": {}}
        assert method == "Browser.setDownloadBehavior"
        behaviors.append(params)

    def click(**kwargs):
        clicks.append(1)
        if len(clicks) == 1:
            # Another Chrome tab downloads a file while WhatsApp fetches ours.
            handlers["Browser.downloadWillBegin"](
                {"frameId": "other-tab", "guid": "other", "suggestedFilename": name}
            )
            handlers["Browser.downloadProgress"]({"guid": "other", "state": "completed"})
            return
        stage = Path(behaviors[0]["downloadPath"])
        (stage / "chosen").write_bytes(b"report")
        handlers["Browser.downloadWillBegin"](
            {"frameId": "chat-tab", "guid": "chosen", "suggestedFilename": name}
        )
        handlers["Browser.downloadProgress"]({"guid": "chosen", "state": "completed"})

    session = SimpleNamespace(send=send, on=handlers.__setitem__, detach=lambda: None)
    page = SimpleNamespace(
        context=SimpleNamespace(new_cdp_session=lambda _: session), wait_for_timeout=lambda _: None
    )
    button = SimpleNamespace(
        click=click, is_visible=lambda: True, locator=lambda _: SimpleNamespace(count=lambda: 0)
    )
    path = downloads.save_download(page, button, tmp_path, lambda f: f, expected=name, direct=True)
    assert path == tmp_path / name
    assert path.read_bytes() == b"report"
    assert behaviors[-1] == {"behavior": "default"}
    assert list(tmp_path.iterdir()) == [path]
