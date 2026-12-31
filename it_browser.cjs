// Run only against a disposable demo using Django's local email backend.
const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");
const keys = Object.fromEntries(
  fs
    .readFileSync(process.argv[2], "utf8")
    .trim()
    .split(/\r?\n/)
    .map((s) => s.split(" / ")),
);
const origin = "http://127.0.0.1:" + Number(process.env.UCMS_TEST_PORT || 8765);
const tag = randomUUID().slice(0, 8),
  username = "help" + tag;
const errors = [];
const click = (root, name) =>
  root.getByRole("button", { name, exact: true }).click();
async function pageFor(browser, width = 1360) {
  const p = await browser.newPage({ viewport: { width, height: 920 } });
  p.setDefaultTimeout(12000);
  p.on("pageerror", (e) => errors.push(e.message));
  return p;
}
async function login(browser, id, width) {
  const p = await pageFor(browser, width);
  await p.goto(origin);
  await p.fill("[name=id]", id);
  await p.fill("[name=password]", keys[id]);
  await click(p, "Sign in");
  await p.locator("main,section").first().waitFor();
  return p;
}
async function nav(p, name) {
  if (p.viewportSize().width < 800) await click(p, "Menu");
  await click(p.locator("aside"), name);
}
async function api(p, url, form) {
  const token = (await p.context().cookies()).find(
    (c) => c.name === "csrftoken",
  );
  const response = await p.request.fetch(origin + "/api/" + url + "/", {
    method: form ? "POST" : "GET",
    form,
    headers: { "X-CSRFToken": token.value },
  });
  assert.equal(response.status(), 200, url);
  return response.json();
}
async function changePassword(browser, subject) {
  const files = fs
    .readdirSync("private/email")
    .map((f) => fs.readFileSync(path.join("private/email", f), "utf8"));
  const mail = files.find(
    (m) => m.includes(username + "@example.test") && m.includes(subject),
  );
  assert.ok(mail, "Expected local message");
  const link = mail.split(/\r?\n/).find((s) => s.startsWith(origin + "/?uid="));
  assert.ok(link, "Expected local setup or reset link");
  const page = await pageFor(browser);
  await page.goto(link);
  keys[username] = randomUUID() + "!";
  await page.fill("[name=new_password1]", keys[username]);
  await page.fill("[name=new_password2]", keys[username]);
  await click(page, "Change password");
  await page.getByText("Password updated. Sign in again.").waitFor();
  await page.close();
}
async function walkthrough(browser) {
  for (const width of [375, 1360]) {
    const p = await login(browser, "it", width);
    await p.getByText("IT service desk", { exact: true }).waitFor();
    assert.ok(
      (await api(p, "office")).local_mail,
      "Use the local mailbox for this test",
    );
    if (process.env.SCREENSHOTS)
      await p.screenshot({
        path: path.join(process.env.SCREENSHOTS, "it-" + width + ".png"),
        fullPage: true,
      });
    for (const name of [
      "Overview",
      "Accounts",
      "Support tickets",
      "Notices",
      "Results",
      "System & backups",
      "Activity",
    ]) {
      await nav(p, name);
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        name + " " + width,
      );
    }
    await nav(p, "Accounts");
    await click(p, "Create account");
    const dlg = p.getByRole("dialog");
    assert.ok(await dlg.evaluate((el) => el.scrollWidth <= el.clientWidth));
    await click(dlg, "Close");
    await p.close();
    console.log("IT navigation and account form passed at", width);
  }
  const p = await login(browser, "it");
  const panel = p.getByRole("dialog");
  async function confirm(name) {
    await click(panel, name);
    await panel.waitFor({ state: "hidden" });
    await p.getByRole("status").waitFor();
  }
  await nav(p, "Accounts");
  await click(p, "Create account");
  await panel.locator("[name=role]").selectOption("Student");
  for (const [key, value] of Object.entries({
    username,
    name: "Support Demo",
    number: "SUP-" + tag,
    email: username + "@example.test",
  })) {
    await panel.locator("[name=" + key + "]").fill(value);
  }
  await confirm("Create account");
  await changePassword(browser, "Set your UCMS password");
  const student = await login(browser, username, 375);
  await nav(student, "Technical support");
  const subject = "Portal not loading " + tag;
  await student.locator("[name=subject]").fill(subject);
  await student.locator("[name=message]").fill("Can you help with my browser?");
  await click(student, "Open ticket");
  await student.getByText(subject, { exact: false }).first().waitFor();
  await p.reload();
  await nav(p, "Support tickets");
  const support = p.locator("details").filter({ hasText: subject });
  await support.locator("summary").click();
  await support.locator("select[name=priority]").selectOption("High");
  await click(support, "Assign to me");
  await support.getByText("High priority").waitFor();
  await support
    .locator("textarea")
    .fill("Update the browser and sign in again.");
  await support.getByRole("checkbox").check();
  await click(support, "Send reply");
  await support.getByText("Resolved", { exact: true }).waitFor();
  await click(student, "Refresh");
  const owner = student.locator("details").filter({ hasText: subject });
  await owner.locator("summary").click();
  await owner.getByText("Update the browser and sign in again.").waitFor();
  await nav(p, "System & backups");
  await click(p, "Create backup");
  await confirm("Create backup");
  await click(p.locator(".entry").first(), "Restore");
  await confirm("Restore missing tickets");
  await nav(p, "Accounts");
  await click(p, "Manage " + username);
  await click(panel, "Reset password");
  await confirm("Send password reset");
  await changePassword(browser, "UCMS password reset");
  await student.reload();
  await student.getByRole("button", { name: "Sign in", exact: true }).waitFor();
  const fresh = await login(browser, username);
  await click(p, "Manage " + username);
  await click(panel, "Disable account");
  await confirm("Disable account");
  await fresh.reload();
  await fresh.getByRole("button", { name: "Sign in", exact: true }).waitFor();
  await click(p, "Manage " + username);
  await click(panel, "Activate account");
  await confirm("Activate account");
  const restored = await login(browser, username);
  await nav(p, "Notices");
  await p.selectOption("[name=to]", "Student");
  await p.fill("[name=message]", "Maintenance " + tag);
  p.once("dialog", (dlg) => dlg.accept());
  await click(p, "Send notice");
  await p.getByText("Notice sent to", { exact: false }).waitFor();
  assert.ok(
    (await api(restored, "student/notifications")).some(
      (a) => a.message === "Maintenance " + tag,
    ),
  );
  console.log(
    "Invitation, login, support, backup, password reset, deactivation and notices passed",
  );
  const ram = await login(browser, "ram");
  const teacher = await login(browser, "teacher");
  const course = (await api(teacher, "teacher/dashboard")).groups.find((g) =>
    g.title.includes("C Programming"),
  );
  const exam = "IT exam " + tag;
  await api(teacher, "teacher/marks", {
    course: course.id,
    student: course.students.find((s) => s.name === "Ram").id,
    exam,
    internal: 16,
    external: 56,
    practical: 10,
  });
  const coord = await login(browser, "coord");
  const result = (await api(coord, "coordinator")).results.find(
    (r) => r.exam === exam,
  );
  await api(coord, "coordinator", { action: "verify", id: result.id });
  const chief = await login(browser, "chief");
  await api(chief, "office", { action: "advance", id: result.id });
  assert.ok(!(await api(ram, "student/results")).some((r) => r.exam === exam));
  await p.reload();
  await nav(p, "Results");
  await click(p.locator(".entry").filter({ hasText: exam }), "Publish");
  await confirm("Publish result");
  assert.equal(
    (await api(ram, "student/results")).find((r) => r.exam === exam).total,
    82,
  );
  assert.ok(
    !(await api(restored, "student/results")).some((r) => r.exam === exam),
  );
  await click(p, "Sign out");
  await p.getByRole("button", { name: "Sign in", exact: true }).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Approved result publication, student privacy and sign-out passed",
  );
}
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    await walkthrough(browser);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
