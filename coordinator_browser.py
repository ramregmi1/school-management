"""Browser integration run against a disposable demo instance only."""

import os, sys, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

keys = dict(
    x.split(" / ") for x in Path(sys.argv[1]).read_text().splitlines() if " / " in x
)
with sync_playwright() as w:
    browser = w.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    errors = []

    def login(uid, width=1360):
        page = browser.new_page(viewport={"width": width, "height": 950})
        page.set_default_timeout(12000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto("http://127.0.0.1:8765/")
        page.fill("[name=id]", uid)
        page.fill("[name=password]", keys[uid])
        page.locator("form button").click()
        page.wait_for_selector("main")
        return page

    def nav(page, name):
        if page.viewport_size["width"] < 800:
            page.get_by_role("button", name="Menu", exact=True).click()
        page.locator("aside").get_by_role("button", name=name, exact=True).click()
        page.locator("article").first.wait_for()

    for width in [1360, 375]:
        p = login("coord", width)

        def click(name):
            p.get_by_role("button", name=name, exact=True).first.click()

        p.screenshot(path=f"/tmp/coordinator{width}.png")
        for name in p.locator("aside button").all_text_contents()[:-1]:
            nav(p, name)
            if name == "Academic reports":
                p.locator("table").wait_for()
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                name,
            )
        with p.expect_download() as download:
            click("Export CSV")
        assert "Ram" in Path(download.value.path()).read_text()
        click("Teachers")
        p.get_by_role("columnheader", name="Hours").wait_for()
        nav(p, "Class routine")
        click("Generate")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if width == 1360:
            now = datetime.now(timezone(timedelta(hours=5, minutes=45)))
            p.fill("[name=start]", (now + timedelta(days=32)).date().isoformat())
            p.fill("[name=rooms]", "Hall 3, Hall 4")
            click("Preview routine")
            click("Publish routine")
            p.get_by_text("Published 8 sessions", exact=False).first.wait_for()
            assert "Hall 3" in p.locator("section").inner_text()
            nav(p, "Attendance")
            p.get_by_role("combobox", name="Ram attendance").select_option("Leave")
            p.locator("select[aria-label$='attendance']").first.select_option("Late")
            click("Save attendance")
            p.get_by_text("Saved 2 attendance records").wait_for()
            nav(p, "Assign work")
            msg = "Coordinator review " + uuid.uuid4().hex[:8]
            p.fill("textarea", msg)
            p.fill("[name=due]", (now + timedelta(days=2)).strftime("%Y-%m-%dT18:00"))
            click("Assign task")
            p.get_by_text(msg, exact=True).first.wait_for()
            student = login("ram")
            nav(student, "Assignments")
            row = student.locator(".row").filter(has_text=msg).first
            row.locator("[name=reply]").fill("Read the new instructions")
            row.get_by_text("Respond", exact=True).click()
            row.get_by_text("Read the new instructions", exact=False).wait_for()
            p.get_by_text("Read the new instructions", exact=False).first.wait_for()
            p.locator("[name=feedback]").first.fill("Accepted")
            click("Send feedback")
            p.locator(".task .tag").filter(has_text="Completed").first.wait_for()
            student.close()
            nav(p, "Teacher allocation")
            code = "LAB" + uuid.uuid4().hex[:5]
            p.fill("[name=title]", "Integration Lab")
            p.fill("[name=code]", code)
            p.locator("form").filter(has_text="Allocate teacher").locator(
                "select"
            ).select_option(index=1)
            click("Allocate teacher")
            p.get_by_text("Integration Lab · " + code).wait_for()
        assert not errors, errors
        print("Coordinator", width, "passed", flush=True)
        p.close()
    browser.close()
