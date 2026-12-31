// Run against a fresh, disposable UCMS demo only. This adds test data.
const { chromium } = require("playwright");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");

const keys = Object.fromEntries(
  fs
    .readFileSync(process.argv[2], "utf8")
    .trim()
    .split(/\r?\n/)
    .filter((x) => x.includes(" / "))
    .map((x) => x.split(" / ")),
);
const origin = "http://127.0.0.1:" + Number(process.env.UCMS_TEST_PORT || 8765);
const tag = randomUUID().slice(0, 8);
const username = "student-" + tag;
const name = "Aasha " + tag;
const exam = "Final " + tag;
const button = (root, name) => root.getByRole("button", { name, exact: true });
const click = (root, name) => button(root, name).click();
const errors = [];

async function login(browser, id, width = 1360) {
  const p = await browser.newPage({ viewport: { width, height: 920 } });
  p.setDefaultTimeout(12000);
  p.on("pageerror", (err) => errors.push(err.message));
  await p.goto(origin);
  await p.fill("[name=id]", id);
  await p.fill("[name=password]", keys[id]);
  await click(p, "Sign in");
  await p.locator("main, section").first().waitFor();
  return p;
}
async function nav(p, name) {
  if (p.viewportSize().width <= 800) await click(p, "Menu");
  await click(p.locator("aside"), name);
}
async function api(p, path, form) {
  const token = (await p.context().cookies()).find(
    (c) => c.name === "csrftoken",
  );
  const response = await p.request.fetch(origin + "/api/" + path + "/", {
    method: form ? "POST" : "GET",
    form,
    headers: { "X-CSRFToken": token.value },
  });
  assert.equal(response.status(), 200, path);
  return response.json();
}
async function checkSize(p, label) {
  assert.ok(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    label,
  );
}
async function walkthrough(browser) {
  for (const width of [375, 1360]) {
    const p = await login(browser, "desk", width);
    await p.getByText("Front desk", { exact: true }).waitFor();
    if (process.env.SCREENSHOTS)
      await p.screenshot({
        path: process.env.SCREENSHOTS + "/desk-" + width + ".png",
        fullPage: true,
      });
    for (const page of [
      "Overview",
      "Students",
      "Programs",
      "Sections",
      "Results",
      "Notices",
      "Activity",
    ]) {
      await nav(p, page);
      await checkSize(p, page + " " + width);
    }
    await nav(p, "Students");
    await click(p, "Admit student");
    await checkSize(p, "Admission " + width);
    await click(p, "Close");
    await p.close();
    console.log("Desk layout passed at", width);
  }

  const p = await login(browser, "desk");
  const dialog = p.getByRole("dialog");
  const save = async (label = "Save changes") => {
    await click(dialog, label);
    await dialog.waitFor({ state: "hidden" });
    await p.getByRole("status").waitFor();
  };
  await nav(p, "Programs");
  await click(p, "Add program");
  await dialog.locator("[name=name]").fill("Computing " + tag);
  await dialog.locator("[name=code]").fill(tag);
  await dialog.locator("[name=department]").fill("Applied sciences");
  await dialog.locator("[name=levels]").fill("6");
  await save();
  const entry = p.locator(".entry").filter({ hasText: "Computing " + tag });
  await click(entry, "Add section");
  await dialog.locator("[name=level]").selectOption("1");
  await dialog.locator("[name=label]").fill("C");
  await save();
  await click(entry, "Archive");
  await save("Archive program");
  await click(entry, "Restore");
  await save("Restore program");
  await nav(p, "Students");
  await click(p, "Admit student");
  for (const [key, value] of Object.entries({
    name,
    username,
    number: "UC-" + tag,
    email: username + "@example.test",
  }))
    await dialog.locator("[name=" + key + "]").fill(value);
  async function chooseSection(level) {
    const program = dialog.getByRole("combobox", { name: "Program", exact: true });
    const id = await program
      .locator("option")
      .filter({ hasText: "CSIT" })
      .getAttribute("value");
    await program.selectOption(id);
    const section = dialog.locator("[name=section]");
    const target = section
      .locator("option")
      .filter({ hasText: "Semester " + level + " · A" });
    await section.selectOption(await target.getAttribute("value"));
    await dialog.locator("[name=roll]").fill(tag);
  }
  await chooseSection(1);
  await click(dialog, "Admit student");
  const link = await dialog.getByLabel("Password setup link").inputValue();
  await click(dialog, "Done");
  const row = p.locator("button.studentLine").filter({ hasText: name });
  await row.waitFor();

  const student = await browser.newPage();
  student.setDefaultTimeout(12000);
  student.on("pageerror", (e) => errors.push(e.message));
  await student.goto(link);
  const password = randomUUID() + "!";
  for (const n of ["new_password1", "new_password2"])
    await student.fill("[name=" + n + "]", password);
  await click(student, "Change password");
  await student.fill("[name=id]", username);
  await student.fill("[name=password]", password);
  await click(student, "Sign in");
  await student.locator("main").waitFor();
  assert.equal((await api(student, "student/dashboard")).subjects.length, 4);
  const teacher = await login(browser, "teacher");
  const course = (await api(teacher, "teacher/dashboard")).groups.find((g) =>
    g.title.includes("C Programming"),
  );
  const enrolled = course.students.find((s) => s.name === name);
  await api(teacher, "teacher/marks", {
    course: course.id,
    student: enrolled.id,
    exam,
    internal: 18,
    external: 58,
    practical: 9,
  });
  const coord = await login(browser, "coord");
  const result = (await api(coord, "coordinator")).results.find(
    (r) => r.exam === exam,
  );
  await api(coord, "coordinator", { action: "verify", id: result.id });
  const chief = await login(browser, "chief");
  await api(chief, "office", { action: "advance", id: result.id });
  assert.equal((await api(student, "student/results")).length, 0);
  await p.reload();
  await nav(p, "Results");
  await click(p.locator(".entry").filter({ hasText: exam }), "Publish");
  await save("Publish result");
  await student.reload();
  await nav(student, "Results");
  await student.getByText(exam, { exact: false }).first().waitFor();
  await nav(p, "Students");
  await row.click();
  await click(dialog, "Promote");
  await chooseSection(2);
  await save("Promote student");
  await row.filter({ hasText: "Semester 2" }).waitFor();
  await student.reload();
  await student.locator("main").waitFor();
  const report = await api(student, "student/dashboard");
  assert.equal(report.history.length, 2);
  assert.equal(report.results[0].exam, exam);
  assert.deepEqual(
    report.subjects.map((x) => x.title),
    ["Discrete Structure"],
  );
  assert.deepEqual(errors, []);
  console.log(
    "Desk admission, setup, enrollment, program/section, result handoff and promotion passed",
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
