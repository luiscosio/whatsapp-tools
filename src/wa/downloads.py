"""Save a completed Chrome download from the page that requested it."""

import os
import tempfile
import time
from pathlib import Path


def save_download(page, button, folder, filename_for, *, expected=None, direct=False):
    # The linked Chrome profile uses CDP. Its default browser context can save to
    # Downloads without emitting a Playwright page download event.
    session = page.context.new_cdp_session(page)
    frame = session.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
    target = session.send("Target.getTargetInfo")["targetInfo"]
    context = {"browserContextId": target["browserContextId"]} if target.get("browserContextId") else {}
    started = {}
    finished = {}

    def begin(event):
        if event["frameId"] == frame and (expected is None or event["suggestedFilename"] == expected):
            started[event["guid"]] = event["suggestedFilename"]

    def progress(event):
        if event["guid"] in started:
            finished[event["guid"]] = event["state"]

    session.on("Browser.downloadWillBegin", begin)
    session.on("Browser.downloadProgress", progress)
    try:
        with tempfile.TemporaryDirectory(dir=folder) as stage:
            session.send(
                "Browser.setDownloadBehavior",
                dict(context, behavior="allowAndName", downloadPath=stage, eventsEnabled=True),
            )
            try:
                button.click(timeout=15000)
                deadline = time.monotonic() + 60
                # For uncached documents the first click fetches the media. Once
                # the same download control is ready, click it to save the file.
                retry_after = time.monotonic() + 2
                while time.monotonic() < deadline:
                    page.wait_for_timeout(100)
                    if direct and not started and time.monotonic() >= retry_after and button.is_visible():
                        busy = button.locator('[role="progressbar"],[data-icon*="cancel"]')
                        if not busy.count():
                            direct = False
                            button.click(timeout=5000)
                    for guid, state in finished.items():
                        if state == "canceled":
                            raise OSError("Chrome canceled the attachment download")
                        if state == "completed":
                            dest = folder / filename_for(Path(started[guid]).name)
                            os.replace(Path(stage) / guid, dest)
                            return dest
                raise OSError("Chrome did not finish the attachment download within 60 seconds")
            finally:
                session.send("Browser.setDownloadBehavior", dict(context, behavior="default"))
    finally:
        session.detach()
