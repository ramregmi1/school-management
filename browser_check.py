import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

keys = dict(
    x.strip().split(" / ")
    for x in Path(sys.argv[1]).read_text().splitlines()
    if " / " in x and len(x.split(" / ")) == 2
)
with sync_playwright() as w:
    browser = w.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width in (1360, 375):
        p = browser.new_page(viewport=dict(width=width, height=930))
        errors = []
        p.on("pageerror", lambda ex: errors.append(str(ex)))
        p.set_default_timeout(7000)

        def click(label):
            p.get_by_role("button", name=label, exact=True).first.click()

        def login(name):
            p.goto("http://127.0.0.1:8765/")
            p.fill("[name=id]", name)
            p.fill("[name=password]", keys[name])
            click("Sign in")
            p.wait_for_selector("main")

        login("ram")
        p.screenshot(path=f"/tmp/uc{width}.png")
        for name in p.locator("aside button").all_text_contents()[:-1]:
            if width < 800:
                click("Menu")
            p.locator("aside").get_by_role("button", name=name, exact=True).click()
            p.wait_for_selector("article")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), name
            if name == "Assignments":
                p.locator("textarea").first.fill("Test draft")
                click("Save draft")
                p.get_by_text("Draft ·", exact=False).first.wait_for()
        assert not errors, errors
        print("Student", width, "passed")
        p.context.clear_cookies()
        login("teacher")
        p.screenshot(path=f"/tmp/teacher{width}.png")
        for name in p.locator("aside button").all_text_contents()[:-1]:
            if width < 800:
                click("Menu")
            p.locator("aside").get_by_role("button", name=name, exact=True).click()
            p.wait_for_selector("article")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), name
            if name == "Assignments":
                p.fill("[name=title]", "Practice lab")
                p.fill("[name=body]", "Solve these exercises")
                p.fill("[name=marks]", "10")
                p.fill("[name=due]", "2090-12-30T12:00")
                click("Assign to class")
                p.get_by_text("Practice lab", exact=True).first.wait_for()
        assert not errors, errors
        print("Teacher", width, "passed")
        p.close()
    browser.close()
