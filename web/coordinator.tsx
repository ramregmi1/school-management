import React, { useState, useEffect } from "react";
import {
  CalendarDays,
  Users,
  ClipboardCheck,
  BookCheck,
  ChartNoAxesCombined,
  GraduationCap,
  LogOut,
  Menu,
  Home,
  Send,
  CheckCheck,
  ArrowRight,
  RefreshCw,
  BookOpen,
} from "lucide-react";
import {
  request,
  Form,
  Box,
  Row,
  Button,
  Input,
  File,
  Attachment,
  day,
  pretty,
  at,
} from "./shared";
import "./coordinator.css";
const count = (n, label) => n + " " + label + (n === 1 ? "" : "s");
const tabs = {
  Overview: Home,
  "Class routine": CalendarDays,
  "Teacher allocation": Users,
  Attendance: ClipboardCheck,
  "Assign work": BookCheck,
  Notices: Send,
  "Result review": CheckCheck,
  "Academic reports": ChartNoAxesCombined,
};
const hidden = (name, value) => (
  <input type="hidden" name={name} value={value} />
);
const local = (t) => day(t) + "T" + at(t);
const options = (name, label, items, props: any = {}) => (
  <label>
    {label}
    <select required name={name} {...props}>
      {items.map((x) => (
        <option key={x.id} value={x.id}>
          {x.title || x.name}
        </option>
      ))}
    </select>
  </label>
);
const menu = (name, label, v, init?) =>
  options(
    name,
    label,
    v.map((x) => ({ id: x, title: x })),
    { defaultValue: init },
  );
const period = (x) => pretty(x.start) + " – " + at(x.end);
const taskStatus = (x) =>
  x.finished
    ? "Completed"
    : x.reply
      ? "Submitted"
      : x.due && Date.parse(x.due) < Date.now()
        ? "Overdue"
        : "Pending";

function Generator({ group, classes, send, say, finish }) {
  const [preview, set] = useState<any>();
  const [pending, wait] = useState(false);
  const [error, fail] = useState("");
  async function generate(e) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    f.set("days", f.getAll("weekdays").join(","));
    f.set("action", "preview");
    wait(true);
    fail("");
    set(null);
    try {
      const data = await request("coordinator", f);
      set({ ...data, f });
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function publish() {
    wait(true);
    preview.f.set("token", preview.token);
    const ok = await send("publish")(preview.f);
    wait(false);
    if (ok) finish(preview.rows[0].start);
  }
  return (
    <div className="split">
      <Box name="Build a weekly routine">
        <small>
          Choose a seven-day window and repeat it for up to 16 weeks. Existing
          classes stay in place.
        </small>
        <form
          onSubmit={generate}
          onChange={() => {
            set(null);
            fail("");
          }}
        >
          {hidden("section", group)}
          <div className="pair">
            <Input
              name="start"
              type="date"
              label="Start date"
              min={day(Date.now())}
              defaultValue={day(Date.now() + 8 * 86400000)}
            />
            <Input
              label="Weeks"
              name="weeks"
              type="number"
              min={1}
              max={16}
              defaultValue={1}
            />
          </div>
          <div className="weekday">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((s, i) => (
              <label key={s}>
                <input
                  type="checkbox"
                  value={i}
                  defaultChecked={i !== 5}
                  name="weekdays"
                />
                {s}
              </label>
            ))}
          </div>
          <div className="pair">
            <Input
              name="begin"
              label="First period"
              type="time"
              defaultValue="07:00"
            />
            <Input
              name="periods"
              label="Periods per day"
              type="number"
              min={1}
              max={12}
              defaultValue={4}
            />
            <Input
              name="duration"
              label="Class minutes"
              type="number"
              min={15}
              max={240}
              defaultValue={60}
            />
            <Input
              name="gap"
              label="Break minutes"
              type="number"
              min={0}
              max={120}
              defaultValue={10}
            />
          </div>
          <Input
            name="rooms"
            label="Available rooms, comma separated"
            placeholder="201, 202, Lab A"
          />
          <Input
            name="exclude"
            label="Skip dates (optional)"
            required={false}
            placeholder="YYYY-MM-DD, YYYY-MM-DD"
          />
          <h3>Additional classes per week</h3>
          {classes.map((c) => (
            <div key={c.id} className="quota">
              <div>
                <b>{c.title}</b>
                <small>{c.teacherName}</small>
              </div>
              <input
                aria-label={c.title + " sessions"}
                name={"count_" + c.id}
                required
                type="number"
                min="0"
                max="7"
                defaultValue="2"
              />
              <select aria-label={c.title + " format"} name={"kind_" + c.id}>
                <option>Theory</option>
                <option>Lab</option>
              </select>
            </div>
          ))}
          <Button disabled={pending}>Preview routine</Button>
          {error && (
            <p className="err" role="alert">
              {error}
            </p>
          )}
        </form>
      </Box>
      <Box name={preview ? preview.rows.length + " sessions ready" : "Preview"}>
        {preview ? (
          <>
            <small>
              Check the room, time and teacher before publishing. The preview
              expires in 15 minutes.
            </small>
            {preview.rows.map((s) => (
              <Row
                key={s.start}
                title={s.subject + " · " + s.kind}
                detail={period(s) + " · " + s.room + " · " + s.teacherName}
              />
            ))}
            <Button disabled={pending} onClick={publish}>
              Publish routine
            </Button>
          </>
        ) : (
          <>
            <p>
              Each subject can run once per day in this plan. Set a subject to
              zero to leave it out.
            </p>
            <p>
              Preview checks the room, teacher, section, approved leave and
              campus closures. Students receive updates only after publication.
            </p>
          </>
        )}
      </Box>
    </div>
  );
}
function Routine({ group, classes, send, say, sessions, byId, teachers }) {
  const [mode, modeTo] = useState("Schedule");
  const [from, shift] = useState(day(Date.now()));
  const [edit, change] = useState<any>();
  function pick(next) {
    change(null);
    modeTo(next);
  }
  const end = day(Date.parse(from || day(Date.now())) + 7 * 86400000);
  const visible = sessions.filter(
    (x) => day(x.start) >= from && day(x.start) < end,
  );
  const dates = [...new Set<string>(visible.map((s) => day(s.start)))];
  return (
    <>
      <div className="tools">
        {["Schedule", "Generate", "Add class"].map((t) => (
          <button
            key={t}
            className={t === mode ? "active" : ""}
            onClick={() => pick(t)}
          >
            {t}
          </button>
        ))}
      </div>
      {mode === "Generate" ? (
        <Generator
          {...{ group, classes, send, say }}
          finish={(t) => {
            shift(day(t));
            pick("Schedule");
          }}
        />
      ) : mode === "Schedule" ? (
        <>
          <div className="tools">
            <button
              onClick={() => shift(day(Date.parse(from) - 7 * 86400000))}
              disabled={!from}
            >
              ← Previous
            </button>
            <input
              aria-label="Week starting"
              type="date"
              value={from}
              onChange={(e) => shift(e.target.value)}
            />
            <button
              onClick={() => shift(day(Date.parse(from) + 7 * 86400000))}
              disabled={!from}
            >
              Next →
            </button>
            <button onClick={() => shift(day(Date.now()))}>Today</button>
          </div>
          {!dates.length && <Box name="No classes in this week" />}
          {dates.map((k) => (
            <Box name={k} key={k}>
              {visible
                .filter((x) => day(x.start) === k)
                .map((x) => (
                  <Row
                    key={x.id}
                    title={
                      at(x.start) +
                      " – " +
                      at(x.end) +
                      " · " +
                      byId[x.course].title
                    }
                    detail={[x.teacherName, x.kind, x.room].join(" · ")}
                  >
                    {x.cancelled ? (
                      <span className="tag Cancelled">Cancelled</span>
                    ) : Date.parse(x.start) > Date.now() ? (
                      <button
                        className="link"
                        onClick={() => {
                          change(x);
                          modeTo("Edit");
                          window.scrollTo(0, 0);
                        }}
                      >
                        Edit class
                      </button>
                    ) : (
                      <span className="tag">
                        {Date.parse(x.end) > Date.now()
                          ? "Ongoing"
                          : "Completed"}
                      </span>
                    )}
                  </Row>
                ))}
            </Box>
          ))}
        </>
      ) : (
        <Box
          name={
            edit ? "Edit " + byId[edit.course].title : "Add a single session"
          }
        >
          <Form
            key={edit?.id || 0}
            label={edit ? "Save changes" : "Schedule class"}
            submit={async (f) => {
              if (!(await send(edit ? "edit" : "single")(f))) return false;
              shift(String(f.get("start")).slice(0, 10));
              pick("Schedule");
            }}
          >
            {edit ? (
              <>
                {hidden("id", edit.id)}
                {hidden("revision", edit.revision)}
              </>
            ) : (
              options("course", "Subject", classes)
            )}
            <div className="pair">
              {["start", "end"].map((k) => (
                <Input
                  key={k}
                  type="datetime-local"
                  label={k === "start" ? "Starts" : "Ends"}
                  name={k}
                  defaultValue={edit ? local(edit[k]) : ""}
                />
              ))}
            </div>
            {edit &&
              options(
                "instructor",
                "Teacher for this session only",
                teachers.map((t) => ({
                  ...t,
                  title: t.name + " · " + t.number,
                })),
                { defaultValue: edit.teacher },
              )}
            {menu(
              "kind",
              "Format",
              ["Theory", "Lab", "Online", "Exam"],
              edit?.kind,
            )}
            <Input name="room" label="Room" defaultValue={edit?.room} />
            <Input
              name="link"
              type="url"
              label="Online link"
              required={false}
              defaultValue={edit?.link}
            />
            <Input
              name="instructions"
              label="Instructions"
              required={false}
              defaultValue={edit?.instructions}
            />
          </Form>
          {edit && (
            <details>
              <summary>Cancel this class</summary>
              <p>Students and the assigned teacher will be notified.</p>
              <Form
                label="Confirm cancellation"
                submit={send("cancel")}
                after={() => pick("Schedule")}
              >
                {hidden("id", edit.id)}
                {hidden("revision", edit.revision)}
              </Form>
            </details>
          )}
        </Box>
      )}
    </>
  );
}

function Roll({ sessions, byId, send }) {
  const past = sessions
    .filter((x) => !x.cancelled && Date.parse(x.start) <= Date.now())
    .reverse();
  const [id, choose] = useState(0);

  const x = past.find((s) => s.id === id) || past[0];
  if (!x) return <Box name="No sessions have started yet" />;
  const c = byId[x.course];
  const field = (person, name, detail, staff = false) => (
    <Row key={person} title={name} detail={detail}>
      {hidden("was_" + person, x.marks[person] || "")}
      <select
        aria-label={name + " attendance"}
        name={"mark_" + person}
        defaultValue={x.marks[person] || ""}
      >
        <option value="">Unmarked</option>
        {["Present", "Absent", "Late", "Leave"].map((v) => (
          <option key={v}>{v}</option>
        ))}
      </select>
    </Row>
  );
  return (
    <Box name="Session register">
      {options(
        "session",
        "Started classes",
        past.map((x) => ({
          id: x.id,
          title: period(x) + " · " + byId[x.course].title + " · " + x.room,
        })),
        {
          value: x.id,
          onChange: (e) => {
            choose(Number(e.target.value));
          },
        },
      )}
      <Form
        key={x.id + JSON.stringify(x.marks)}
        submit={send("roll")}
        label="Save attendance"
      >
        {hidden("id", x.id)}
        <h3>Teacher</h3>
        {field(x.teacher, x.teacherName, c.title, true)}
        <div className="flex justify-between gap-3">
          <h3>Students · {c.students.length}</h3>
          <button
            type="button"
            className="link"
            onClick={(e) => {
              for (const student of c.students) {
                const sel = e.currentTarget.form.elements.namedItem(
                  "mark_" + student.id,
                ) as HTMLSelectElement;
                if (!sel.value) sel.value = "Present";
              }
            }}
          >
            Mark remaining present
          </button>
        </div>
        {c.students.map((s) => field(s.id, s.name, "Roll " + s.roll))}
        <small>
          Only saved marks count toward attendance. Changes are recorded in the
          activity log.
        </small>
      </Form>
    </Box>
  );
}
function Tasks({ classes, send, notices, tasks }) {
  const [id, pick] = useState(0);
  const [status, filter] = useState("All");
  const c = classes.find((x) => x.id === id) || classes[0];
  const choices = [
    { id: "All", name: "Teacher and students" },
    { id: "Students", name: "All registered students" },
    { id: "Teachers", name: "Teacher · " + c.teacherName },
    { id: "SectionTeachers", name: "All teachers in this section" },
    ...c.students.map((x) => ({
      id: x.id,
      name: x.name + " · Roll " + x.roll,
    })),
  ];
  const list = tasks.filter(
    (t) => status === "All" || taskStatus(t) === status,
  );
  return (
    <div className="split">
      <Box name={notices ? "Send a targeted notice" : "Assign a task"}>
        {options("subject", "Subject", classes, {
          value: c.id,
          onChange: (e) => pick(Number(e.target.value)),
        })}
        <Form
          key={c.id}
          label={notices ? "Send notice" : "Assign task"}
          submit={send(notices ? "notice" : "assign")}
        >
          {hidden("course", c.id)}
          {options("audience", "Recipient", choices)}
          <label>
            {notices ? "Notice" : "Instructions"}
            <textarea required name="message" />
          </label>
          {!notices && (
            <>
              {menu("priority", "Priority", ["Normal", "High", "Urgent"])}
              <Input name="due" label="Deadline" type="datetime-local" />
              <File />
            </>
          )}
        </Form>
      </Box>
      {notices ? (
        <Box name="Class audience">
          <p>{c.group}</p>
          <p>
            {c.teacherName} · {count(c.students.length, "registered student")}
          </p>
          <small>
            The recipient selection above determines who gets this notice.
          </small>
        </Box>
      ) : (
        <Box
          name="Task tracker"
          link={
            <select
              aria-label="Task status"
              value={status}
              onChange={(e) => filter(e.target.value)}
            >
              {["All", "Pending", "Overdue", "Submitted", "Completed"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          }
        >
          {list.map((t) => (
            <div key={t.id} className="task">
              <Row
                title={t.owner + " · " + t.role}
                detail={t.priority + (t.due ? " · Due " + pretty(t.due) : "")}
              >
                <span className="tag">{taskStatus(t)}</span>
              </Row>
              <p>{t.text}</p>
              <Attachment href={t.file} />
              {t.reply && (
                <p>
                  <b>Response</b> {t.reply}
                </p>
              )}
              {t.feedback && <small>Feedback · {t.feedback}</small>}
              {t.reply && !t.finished && (
                <Form submit={send("review")} label="Send feedback">
                  {hidden("id", t.id)}
                  <Input name="feedback" label="Review comments" />
                  {menu("decision", "Decision", ["Complete", "Return"])}
                </Form>
              )}
            </div>
          ))}
          {!list.length && <small>No tasks in this view.</small>}
        </Box>
      )}
    </div>
  );
}
function Reports({ group, classes, heading }) {
  const [table, set] = useState("Students"),
    [result, show] = useState<any>(),
    [course, pick] = useState(""),
    [start, from] = useState(""),
    [end, until] = useState(""),
    [error, fail] = useState("");
  const timed = ["Students", "Teachers"].includes(table);
  useEffect(() => {
    let live = true;
    fail("");
    show(null);
    const query = new URLSearchParams({
      section: String(group),
      course,
      start: timed ? start : "",
      end: timed ? end : "",
    });
    fetch("/api/coordinator/reports/?" + query)
      .then((r) => r.json())
      .then((d) => {
        if (live) {
          if (!d.tables) throw Error(d.error || "Could not read report");
          show(d);
        }
      })
      .catch((e) => live && fail(e.message));
    return () => {
      live = false;
    };
  }, [group, course, start, end, timed]);
  const t = result?.tables[table];
  function csv() {
    const encode = (v) => {
      const x = String(v);
      return (
        '"' +
        (/^[\s]*[+=@-]/.test(x) ? "'" : "") +
        x.replaceAll('"', '""') +
        '"'
      );
    };
    const contents = [t.columns, ...t.rows]
      .map((r) => r.map(encode).join(","))
      .join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(["\ufeff" + contents], { type: "text/csv;charset=utf-8" }),
    );
    a.download = "UCMS-" + table + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <>
      <div className="tools">
        {["Students", "Teachers", "Performance", "Tasks"].map((k) => (
          <button
            key={k}
            onClick={() => set(k)}
            className={table === k ? "active" : ""}
          >
            {k}
          </button>
        ))}
      </div>
      <div className="tools">
        <label>
          Subject
          <select value={course} onChange={(e) => pick(e.target.value)}>
            <option value="">All subjects</option>
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>
        </label>
        {timed && (
          <>
            <Input
              name="start"
              label="From"
              type="date"
              value={start}
              required={false}
              onChange={(e) => from(e.target.value)}
            />
            <Input
              name="end"
              label="Through"
              type="date"
              value={end}
              required={false}
              onChange={(e) => until(e.target.value)}
            />
          </>
        )}
      </div>
      <Box name={table + (timed ? " · attendance" : "")}>
        {error && <p role="alert">{error}</p>}
        <p>
          {heading}
          {timed
            ? " · " + (start || "Beginning") + " to " + (end || "latest")
            : ""}
        </p>
        {t && (
          <>
            <small>
              {timed
                ? "Rates use recorded sessions and campus leave and lateness rules. Low means below " +
                  result.threshold +
                  "%. Exams and cancellations are excluded. Hours include planned sessions."
                : table === "Performance"
                  ? "Published results only. The average gives each assessment equal weight."
                  : "Coordinator tasks counted per recipient."}
            </small>
            <div className="tools mt-4">
              <Button onClick={csv}>Export CSV</Button>
              <button className="link" onClick={() => window.print()}>
                Print / Save PDF
              </button>
            </div>
            <div className="sheet">
              <table>
                <thead>
                  <tr>
                    {t.columns.map((x) => (
                      <th key={x}>{x}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {t.rows.map((row, i) => (
                    <tr key={i}>
                      {row.map((x, k) => (
                        <td key={k} className={x === "Low" ? "err" : ""}>
                          {x}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {!t.rows.length && <p>No matching records.</p>}
          </>
        )}
      </Box>
    </>
  );
}
export function Coordinator({ data, load, exit, dark, theme }) {
  const [active, choose] = useState("Overview"),
    [sid, filter] = useState(0),
    [menuOpen, open] = useState(false),
    [message, say] = useState("");
  useEffect(() => {
    if (!message) return;
    const t = setTimeout(() => say(""), 6500);
    return () => clearTimeout(t);
  }, [message]);
  const group = data.sections.find((x) => x.id === sid) || data.sections[0];
  const classes = data.courses.filter((x) => x.section === group?.id);
  const byId = Object.fromEntries(classes.map((x) => [x.id, x]));
  const sessions = data.sessions.filter((x) => byId[x.course]);
  const tasks = data.tasks.filter((x) => !x.course || byId[x.course]);
  const results = data.results.filter((x) => byId[x.course]);
  const pending = results.filter((x) => x.state === "Submitted");
  const today = sessions.filter(
    (x) => day(x.start) === day(Date.now()) && !x.cancelled,
  );
  const visit = (name) => {
    choose(name);
    open(false);
    window.scrollTo(0, 0);
  };
  const send = (action) => async (f: FormData) => {
    f.set("action", action);
    try {
      const result = await request("coordinator", f);
      say(result.message);
      await load();
      return true;
    } catch (e) {
      say(e.message);
      return false;
    }
  };
  const teacherPicker = (c?) => (
    <label>
      Teacher
      <select required name="teacher" defaultValue="">
        <option value="">Select teacher</option>
        {data.teachers
          .filter((x) => x.id !== c?.teacher)
          .map((x) => (
            <option key={x.id} value={x.id}>
              {x.name} · {x.number}
            </option>
          ))}
      </select>
    </label>
  );
  function content() {
    if (!group)
      return (
        <Box name="No sections assigned">
          <p>
            Ask the institution administrator to assign your program and
            sections.
          </p>
        </Box>
      );
    if (active === "Teacher allocation")
      return (
        <div className="split">
          <Box name="Teaching assignments">
            <small>
              Changing the teacher transfers course access and upcoming
              sessions. Past sessions keep the recorded teacher.
            </small>
            {classes.map((c) => (
              <Row
                key={c.id}
                title={c.title + " · " + c.code}
                detail={
                  c.teacherName + " · " + count(c.students.length, "student")
                }
              >
                <details>
                  <summary>Reassign</summary>
                  <Form label="Confirm transfer" submit={send("allocate")}>
                    {hidden("course", c.id)}
                    {teacherPicker(c)}
                  </Form>
                </details>
              </Row>
            ))}
          </Box>
          <Box name="Add a subject">
            <small>
              Registers the current students in {group.title} for this subject.
            </small>
            <Form label="Allocate teacher" submit={send("create")}>
              {hidden("section", group.id)}
              <Input label="Subject name" name="title" />
              <Input label="Subject code" name="code" />
              {teacherPicker()}
            </Form>
          </Box>
        </div>
      );
    if (!classes.length)
      return (
        <Box name="No subjects yet">
          <button className="link" onClick={() => visit("Teacher allocation")}>
            Allocate the first teacher
          </button>
        </Box>
      );
    switch (active) {
      case "Class routine":
        return (
          <Routine
            group={group.id}
            teachers={data.teachers}
            {...{ classes, send, say, sessions, byId }}
          />
        );
      case "Attendance":
        return <Roll {...{ sessions, byId, send }} />;
      case "Assign work":
      case "Notices":
        return (
          <Tasks {...{ classes, send, tasks }} notices={active === "Notices"} />
        );
      case "Academic reports":
        return (
          <Reports group={group.id} classes={classes} heading={group.title} />
        );
      case "Result review":
        return (
          <Box name="Assessment records">
            <small>
              Verified results go to the chief for approval. Only authorized
              staff can publish them.
            </small>
            {results.map((r) => (
              <Row
                key={r.id}
                title={
                  r.student + " · " + byId[r.course].title + " · " + r.exam
                }
                detail={
                  "Internal " +
                  r.internal +
                  " · External " +
                  r.external +
                  " · Practical " +
                  r.practical +
                  " · Total " +
                  (r.internal + r.external + r.practical) +
                  "/100"
                }
              >
                {r.state === "Submitted" ? (
                  <Form submit={send("verify")} label="Verify marks">
                    {hidden("id", r.id)}
                  </Form>
                ) : (
                  <span className="tag">{r.state}</span>
                )}
              </Row>
            ))}
            {!results.length && <p>No assessments submitted.</p>}
          </Box>
        );
      default:
        return (
          <>
            <div className="welcome">
              <div>
                <small>{group.title}</small>
                <h1>Welcome, {data.name.split(" ")[0]}</h1>
                <p>
                  {count(
                    new Set(classes.flatMap((c) => c.students.map((s) => s.id)))
                      .size,
                    "student",
                  )}{" "}
                  · {count(classes.length, "subject")} ·{" "}
                  {count(
                    new Set(classes.map((c) => c.teacher)).size,
                    "teacher",
                  )}
                </p>
              </div>
              <Button onClick={() => visit("Class routine")}>
                Plan classes <ArrowRight size={17} />
              </Button>
            </div>
            <div className="stats">
              {[
                ["Classes today", today.length, CalendarDays, "Class routine"],
                ["To verify", pending.length, CheckCheck, "Result review"],
                [
                  "Task replies",
                  tasks.filter((t) => taskStatus(t) === "Submitted").length,
                  BookCheck,
                  "Assign work",
                ],
                [
                  "Overdue",
                  tasks.filter((t) => taskStatus(t) === "Overdue").length,
                  ClipboardCheck,
                  "Assign work",
                ],
              ].map(([k, n, I, target]: any) => (
                <button key={k} onClick={() => visit(target)}>
                  <I />
                  <div>
                    <small>{k}</small>
                    <h2>{n}</h2>
                  </div>
                </button>
              ))}
            </div>
            <div className="split">
              <div>
                <Box
                  name="Today’s classes"
                  link={
                    <button
                      className="link"
                      onClick={() => visit("Attendance")}
                    >
                      Open register
                    </button>
                  }
                >
                  {today.map((s) => (
                    <div className="lesson" key={s.id}>
                      <div>
                        <b>{at(s.start)}</b>
                        <small>{at(s.end)}</small>
                      </div>
                      <div>
                        <b>{byId[s.course].title}</b>
                        <small>
                          {s.teacherName} · {s.room}
                        </small>
                      </div>
                      <span className="tag">{s.kind}</span>
                    </div>
                  ))}
                </Box>
                <Box
                  name="Section workload"
                  link={
                    <button
                      className="link"
                      onClick={() => visit("Academic reports")}
                    >
                      View reports
                    </button>
                  }
                >
                  {classes.map((c) => (
                    <Row key={c.id} title={c.title} detail={c.teacherName}>
                      {
                        sessions.filter(
                          (s) =>
                            s.course === c.id &&
                            !s.cancelled &&
                            day(s.start) >= day(Date.now()) &&
                            day(s.start) < day(Date.now() + 7 * 86400000),
                        ).length
                      }{" "}
                      this week
                    </Row>
                  ))}
                </Box>
              </div>
              <div>
                <Box name="Tasks to review">
                  {tasks
                    .filter((t) => t.reply && !t.finished)
                    .slice(0, 5)
                    .map((t) => (
                      <Row key={t.id} title={t.owner} detail={t.text}>
                        <button
                          className="link"
                          onClick={() => visit("Assign work")}
                        >
                          Review
                        </button>
                      </Row>
                    ))}
                </Box>
                <Box name="My recent activity">
                  {data.activity.slice(0, 5).map((x, i) => (
                    <Row key={i} title={x.action} detail={pretty(x.created)} />
                  ))}
                </Box>
              </div>
            </div>
          </>
        );
    }
  }
  return (
    <div className="coord">
      <aside className={menuOpen ? "open" : ""}>
        <div className="logo">
          <GraduationCap size={32} /> UCMS
        </div>
        <small>Coordinator portal</small>
        {Object.entries(tabs).map(([name, I]) => (
          <button
            key={name}
            className={active === name ? "active" : ""}
            onClick={() => visit(name)}
          >
            <I size={18} />
            {name}
          </button>
        ))}
        <button onClick={exit}>
          <LogOut size={18} />
          Sign out
        </button>
      </aside>
      {menuOpen && <button className="overlay" onClick={() => open(false)} />}
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => open(true)}
          >
            <Menu />
          </button>
          <b>{data.campus}</b>
          <div className="flex-1" />
          <button
            aria-label="Refresh"
            onClick={() =>
              load()
                .then(() => say("Up to date"))
                .catch((e) => say(e.message))
            }
          >
            <RefreshCw />
          </button>
          <button className="link" onClick={() => theme(!dark)}>
            {dark ? "Light" : "Dark"}
          </button>
          <span className="avatar">{data.name[0]}</span>
        </header>
        <section>
          <div className="heading">
            <h1>{active}</h1>
            {group && (
              <select
                aria-label="Academic section"
                value={group.id}
                onChange={(e) => filter(Number(e.target.value))}
              >
                {data.sections.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.title}
                  </option>
                ))}
              </select>
            )}
          </div>
          <div key={active + group?.id}>{content()}</div>
          <small className="foot">Nepal time · {data.name} · Coordinator</small>
        </section>
      </main>
      {message && (
        <div className="toast" role="status" onClick={() => say("")}>
          {message}
        </div>
      )}
    </div>
  );
}
