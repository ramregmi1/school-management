import React, { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Building2,
  Check,
  ChevronRight,
  ClipboardCheck,
  Copy,
  GraduationCap,
  Headset,
  History,
  Layers3,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Sun,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { Button, Form, Input, pretty, request } from "./shared";
import "./reception.css";
import { Support } from "./support";

type Program = {
  id: number;
  code: string | null;
  name: string;
  department: string;
  kind: string;
  levels: number;
  active: boolean;
  archived: boolean;
};
type Group = {
  id: number;
  program_id: number;
  level: number;
  batch: string;
  year: string;
  label: string;
  editable: boolean;
};
type Student = {
  id: number;
  name: string;
  username: string;
  number: string;
  email: string;
  address: string;
  phone: string;
  emergency: string;
  dob: string;
  enabled: boolean;
  placement: PlacementRecord | null;
  previous: PlacementRecord[];
};
type PlacementRecord = {
  id: number;
  roll: string;
  since: string;
  section: number;
};
type Mark = {
  id: number;
  student: number;
  section: number;
  subject: string;
  code: string;
  exam: string;
  total: number;
};
type Desk = {
  campus: string;
  name: string;
  today: string;
  programs: Program[];
  students: Student[];
  sections: Group[];
  courses: { section_id: number; name: string; code: string }[];
  results: Mark[];
  activity: { id: number; action: string; created: string }[];
};
const pages = {
  Overview: LayoutDashboard,
  Students: Users,
  Programs: BookOpen,
  Sections: Layers3,
  Results: ClipboardCheck,
  Notices: Megaphone,
  "Technical support": Headset,
  Activity: History,
};
type Page = keyof typeof pages;
type Panel = {
  title: string;
  action: string;
  student?: Student;
  program?: Program;
  section?: Group;
  state?: string;
  result?: Mark;
  link?: string;
};
const byId = <T extends { id: number }>(list: T[], id?: number) =>
  list.find((x) => x.id === id);
const initials = (name: string) =>
  name
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => x[0])
    .join("")
    .toUpperCase();
const hidden = (name: string, value) => (
  <input type="hidden" name={name} value={value} />
);
const matches = (query: string, ...fields: string[]) =>
  fields.join(" ").toLowerCase().includes(query.trim().toLowerCase());
function groupTitle(d: Desk, group?: Group, full = true) {
  if (!group) return "Awaiting enrollment";
  const pr = byId(d.programs, group.program_id)!;
  return (
    `${pr.code || pr.name} · ${pr.kind} ${group.level} · ${group.label}` +
    (full ? ` · Batch ${group.batch} · ${group.year}` : "")
  );
}
function StudentLabel({ s }: { s: Student }) {
  return (
    <div className="person">
      <span className={"monogram tone" + (s.id % 4)}>{initials(s.name)}</span>
      <div>
        <b>{s.name}</b>
        <small>
          {s.number}
          {s.enabled ? "" : " · Disabled"}
        </small>
      </div>
    </div>
  );
}
function Contact({ s }: { s?: Student }) {
  return (
    <div className="fields">
      <Input
        name="name"
        label="Full name"
        defaultValue={s?.name}
        maxLength={150}
      />
      <Input
        name="dob"
        label="Date of birth"
        type="date"
        defaultValue={s?.dob || ""}
        required={false}
      />
      {!s && (
        <>
          <Input name="number" label="Student ID" maxLength={150} />
          <Input
            name="username"
            label="Username"
            maxLength={150}
            autoComplete="off"
          />
          <Input
            name="email"
            label="Student email"
            type="email"
            maxLength={254}
          />
        </>
      )}
      <Input
        name="phone"
        label="Phone"
        type="tel"
        required={false}
        defaultValue={s?.phone}
        maxLength={150}
      />
      <Input
        name="address"
        label="Address"
        required={false}
        defaultValue={s?.address}
        maxLength={150}
      />
      <Input
        name="emergency"
        label="Emergency contact"
        required={false}
        defaultValue={s?.emergency}
        maxLength={150}
      />
    </div>
  );
}
function destinations(d: Desk, panel: Panel) {
  const { student: s, action } = panel;
  const current = s?.placement;
  const from = byId(d.sections, current?.section);
  return d.sections.filter((g) => {
    if (!byId(d.programs, g.program_id)?.active) return false;
    if (!from) return true;
    if (action === "promote")
      return (
        g.program_id === from.program_id &&
        g.batch === from.batch &&
        g.level === from.level + 1
      );
    return (
      g.id !== from.id &&
      (g.program_id !== from.program_id || g.level === from.level)
    );
  });
}
function Placement({ d, panel }: { d: Desk; panel: Panel }) {
  const { action, student } = panel;
  const current = student?.placement;
  const groups = destinations(d, panel);
  const [program, setProgram] = useState("");
  const [section, setSection] = useState("");
  const subjects = d.courses.filter((c) => c.section_id === Number(section));
  const optional = action === "admit";
  if (action === "roll")
    return (
      <>
        {hidden("section", current.section)}
        {hidden("current", current.id)}
        <Input
          name="roll"
          label="Roll number"
          defaultValue={current.roll}
          maxLength={150}
        />
      </>
    );
  return (
    <>
      {current && hidden("current", current.id)}
      {action === "promote" && (
        <small>
          Promotion moves the student to the next level in the same program and
          batch. Previous results and attendance stay in their history.
        </small>
      )}
      {!groups.length ? (
        <p className="hint">
          Create an active section before enrolling. You can still admit this
          student now.
        </p>
      ) : (
        <>
          <label>
            Program
            <select
              aria-label="Program"
              value={program}
              required={!optional}
              onChange={(e) => {
                setProgram(e.target.value);
                setSection("");
              }}
            >
              <option value="">
                {optional ? "Enroll later" : "Select program"}
              </option>
              {d.programs
                .filter((pr) => groups.some((g) => g.program_id === pr.id))
                .map((pr) => (
                  <option key={pr.id} value={pr.id}>
                    {pr.name} · {pr.department}
                  </option>
                ))}
            </select>
          </label>
          {program && (
            <>
              <label>
                Destination section
                <select
                  required
                  name="section"
                  value={section}
                  onChange={(e) => setSection(e.target.value)}
                >
                  <option value="">
                    Select level, section, batch and year
                  </option>
                  {groups
                    .filter((g) => g.program_id === Number(program))
                    .map((g) => (
                      <option key={g.id} value={g.id}>
                        {groupTitle(d, g)}
                      </option>
                    ))}
                </select>
              </label>
              <Input
                name="roll"
                label="Roll number"
                defaultValue={current?.roll}
                maxLength={150}
              />
              {section && (
                <div className="hint">
                  {subjects.length
                    ? "Subjects · " + subjects.map((c) => c.name).join(", ")
                    : "No active subjects yet. New subjects will be added when allocated."}
                </div>
              )}
            </>
          )}
        </>
      )}
    </>
  );
}
function ProgramFields({ d, program: p }: { d: Desk; program?: Program }) {
  const locked = d.sections.some((g) => g.program_id === p?.id);
  return (
    <>
      <Input
        label="Program name"
        name="name"
        defaultValue={p?.name}
        maxLength={150}
      />
      <div className="fields">
        <Input
          label="Program code"
          name="code"
          defaultValue={p?.code || ""}
          maxLength={32}
        />
        <Input
          label="Department"
          name="department"
          defaultValue={p?.department}
          maxLength={150}
        />
        <label>
          Level type
          <select name="kind" defaultValue={p?.kind}>
            {(locked ? [p.kind] : ["Semester", "Year", "Grade"]).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <Input
          label="Number of levels"
          name="levels"
          type="number"
          min={1}
          max={30}
          defaultValue={p?.levels}
        />
      </div>
    </>
  );
}
function SectionFields({ d, panel }: { d: Desk; panel: Panel }) {
  const g = panel.section;
  const [pid, setPid] = useState(g?.program_id || panel.program?.id || 0);
  const pr = byId(d.programs, pid);
  return (
    <>
      <label>
        Program
        <select
          required
          name="program"
          value={pid || ""}
          onChange={(e) => setPid(Number(e.target.value))}
        >
          <option value="">Select program</option>
          {d.programs
            .filter((p) => p.active && (!g || g.program_id === p.id))
            .map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
        </select>
      </label>
      <div className="fields">
        <label>
          {pr?.kind || "Level"}
          <select required name="level" key={pid} defaultValue={g?.level || ""}>
            <option value="">Choose level</option>
            {Array.from({ length: pr?.levels || 0 }, (_, i) => (
              <option key={i}>{i + 1}</option>
            ))}
          </select>
        </label>
        <Input
          label="Section label"
          name="label"
          placeholder="A"
          defaultValue={g?.label}
          maxLength={150}
        />
        <Input
          label="Batch"
          name="batch"
          defaultValue={g?.batch || d.today.slice(0, 4)}
          maxLength={150}
        />
        <Input
          label="Academic year"
          name="year"
          defaultValue={g?.year || d.today.slice(0, 4)}
          maxLength={150}
        />
      </div>
    </>
  );
}
function Dialog({
  d,
  panel,
  open,
  saved,
}: {
  d: Desk;
  panel: Panel;
  open: (p: Panel | null) => void;
  saved: (msg: string) => void;
}) {
  const {
    title,
    action,
    student: s,
    program: p,
    section: g,
    result: r,
  } = panel;
  const ref = useRef<HTMLDialogElement>(null);
  const [error, fail] = useState("");
  const [copied, copy] = useState(false);
  const current = byId(d.sections, s?.placement?.section);
  const move = ["promote", "transfer", "enroll"].includes(action);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  const submit = async (f: FormData) => {
    f.set("action", action);
    fail("");
    try {
      const response = await request("office", f);
      if (response.setup) {
        open({
          title: "Student admitted",
          action: "setup",
          link: location.origin + response.setup,
        });
      } else open(null);
      saved(
        response.setup
          ? ""
          : action === "advance"
            ? "Result published"
            : action === "promote"
              ? "Student promoted"
              : "Changes saved",
      );
    } catch (e) {
      fail(e.message);
      return false;
    }
  };
  return (
    <dialog ref={ref} aria-labelledby="panel-title" onCancel={() => open(null)}>
      <div className="bar">
        <h2 id="panel-title">{title}</h2>
        <button aria-label="Close" onClick={() => open(null)}>
          <X size={20} />
        </button>
      </div>
      {s && (
        <div className="hint">
          <StudentLabel s={s} />
          <p>
            {s.username} · {s.email || "No email"}
          </p>
          <b>{groupTitle(d, current)}</b>
          {s.placement && (
            <small>
              Roll {s.placement.roll} · Since {s.placement.since}
            </small>
          )}
        </div>
      )}
      {action === "setup" ? (
        <>
          <p>
            Share this private setup link only with the student. It expires in
            30 minutes and stops working after they set a password. It won't
            appear here again.
          </p>
          <label>
            Password setup link
            <input
              readOnly
              value={panel.link}
              onFocus={(e) => e.target.select()}
            />
          </label>
          <div className="bar mt-5">
            <button
              className="link"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(panel.link);
                  copy(true);
                } catch {
                  fail("Select the link and copy it manually.");
                }
              }}
            >
              {copied ? <Check size={16} /> : <Copy size={16} />}
              {copied ? "Copied" : "Copy link"}
            </button>
            <Button onClick={() => open(null)}>Done</Button>
          </div>
        </>
      ) : action === "manage" ? (
        <>
          <div className="actions">
            {s.enabled &&
              (current ? (
                <>
                  <Button
                    onClick={() =>
                      open({
                        student: s,
                        title: "Promote student",
                        action: "promote",
                      })
                    }
                  >
                    Promote <ArrowUpRight size={16} />
                  </Button>
                  <button
                    className="secondary"
                    onClick={() =>
                      open({
                        student: s,
                        title: "Transfer student",
                        action: "transfer",
                      })
                    }
                  >
                    Transfer
                  </button>
                  <button
                    className="secondary"
                    onClick={() =>
                      open({ student: s, title: "Change roll", action: "roll" })
                    }
                  >
                    Change roll
                  </button>
                </>
              ) : (
                <Button
                  onClick={() =>
                    open({
                      student: s,
                      title: "Enroll student",
                      action: "enroll",
                    })
                  }
                >
                  Enroll
                </Button>
              ))}
            <button
              className="secondary"
              onClick={() =>
                open({
                  student: s,
                  title: "Edit admission",
                  action: "edit_student",
                })
              }
            >
              Edit admission
            </button>
          </div>
          {!!s.previous.length && (
            <div className="mt-5">
              <h3>Previous enrollments</h3>
              {s.previous.map((record) => (
                <div className="mt-3" key={record.id}>
                  {groupTitle(d, byId(d.sections, record.section))}
                  <small>
                    Roll {record.roll} · Started {record.since}
                  </small>
                </div>
              ))}
            </div>
          )}
        </>
      ) : move && !destinations(d, panel).length ? (
        <>
          <p>
            No eligible section is available.{" "}
            {action === "promote"
              ? "Promotion needs the next level of the same program and batch."
              : "Create a destination section in an active program."}
          </p>
          <Button
            onClick={() =>
              open({
                title: "Add section",
                action: "section",
                program: byId(d.programs, current?.program_id),
              })
            }
          >
            Add section
          </Button>
        </>
      ) : (
        <Form
          submit={submit}
          label={
            [
              "status",
              "advance",
              "promote",
              "transfer",
              "enroll",
              "admit",
            ].includes(action)
              ? title
              : "Save changes"
          }
        >
          {s && hidden("student", s.id)}
          {g && hidden("id", g.id)}
          {p && action !== "section" && hidden("id", p.id)}
          {action === "admit" && (
            <>
              <Contact />
              <h3>Enrollment</h3>
              <Placement d={d} panel={panel} />
              <small>
                You’ll receive a private link for the student to set their
                password.
              </small>
            </>
          )}
          {action === "edit_student" && <Contact s={s} />}
          {(move || action === "roll") && <Placement d={d} panel={panel} />}
          {["program", "edit_program"].includes(action) && (
            <ProgramFields d={d} program={p} />
          )}
          {action === "section" && <SectionFields d={d} panel={panel} />}
          {action === "status" && (
            <>
              {hidden("state", panel.state)}
              <p>
                Set <b>{p.name}</b> to <b>{panel.state.toLowerCase()}</b>?
              </p>
              <small>
                {panel.state === "Active"
                  ? "Sections will be available for enrollment again."
                  : "New enrollment and coordinator changes will stop. Existing enrollments, results and attendance are retained."}
              </small>
            </>
          )}
          {action === "advance" && (
            <>
              {hidden("id", r.id)}
              <StudentLabel s={byId(d.students, r.student)} />
              <p>
                {r.subject} · {r.exam} · <b>{r.total}/100</b>
              </p>
              <small>
                Publishing makes this approved result visible to this student
                and sends a private notification. You can’t undo publication
                here.
              </small>
            </>
          )}
        </Form>
      )}
      {error && <p role="alert">{error}</p>}
    </dialog>
  );
}

function Directory({
  d,
  open,
  compact,
  visit,
}: {
  d: Desk;
  open: (panel: Panel) => void;
  compact: boolean;
  visit: (page: Page) => void;
}) {
  const [query, search] = useState("");
  const [filter, choose] = useState("");
  const [start, offset] = useState(0);
  const students = d.students.filter((s) => {
    const g = byId(d.sections, s.placement?.section);
    return (
      (!filter ||
        (filter === "waiting" ? !g : g?.program_id === Number(filter))) &&
      matches(
        query,
        s.name,
        s.username,
        s.number,
        s.email,
        s.placement?.roll,
        groupTitle(d, g),
      )
    );
  });
  const size = compact ? 6 : 15;
  const first = start < students.length ? start : 0;
  return (
    <article className="directory">
      <div className="bar">
        <h2>{compact ? "Recent admissions" : "Student directory"}</h2>
        {compact && (
          <button className="link" onClick={() => visit("Students")}>
            View all <ArrowRight size={15} />
          </button>
        )}
      </div>
      <div className="filters">
        <label className="query">
          <Search size={17} />
          <input
            type="search"
            value={query}
            aria-label="Search students"
            placeholder="Search by name, ID or roll"
            onChange={(e) => {
              search(e.target.value);
              offset(0);
            }}
          />
        </label>
        <select
          aria-label="Filter students"
          value={filter}
          onChange={(e) => {
            choose(e.target.value);
            offset(0);
          }}
        >
          <option value="">All programs</option>
          <option value="waiting">Awaiting enrollment</option>
          {d.programs.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>
      <div className="studentLine labels">
        <span>Student</span>
        <span>Program &amp; section</span>
        <span>Roll</span>
        <span />
      </div>
      {students.slice(first, first + size).map((s) => (
        <button
          key={s.id}
          className="studentLine"
          aria-label={"Manage " + s.name + " " + s.number}
          onClick={() =>
            open({ action: "manage", title: "Student record", student: s })
          }
        >
          <StudentLabel s={s} />
          <span>
            {s.placement ? (
              groupTitle(d, byId(d.sections, s.placement.section), false)
            ) : (
              <span className="tag">Awaiting enrollment</span>
            )}
          </span>
          <span>{s.placement?.roll || "—"}</span>
          <ChevronRight size={16} />
        </button>
      ))}
      {!students.length && (
        <small className="empty">No matching students.</small>
      )}
      {students.length > size && (
        <div className="bar mt-4">
          <button
            className="link"
            disabled={!first}
            onClick={() => offset(first - size)}
          >
            Previous
          </button>
          <small>
            {first + 1}–{Math.min(students.length, first + size)} of{" "}
            {students.length}
          </small>
          <button
            className="link"
            disabled={first + size >= students.length}
            onClick={() => offset(first + size)}
          >
            Next
          </button>
        </div>
      )}
    </article>
  );
}
export function Reception({
  data: d,
  load,
  exit,
  dark,
  theme,
}: {
  data: Desk;
  load: () => Promise<void>;
  exit: () => void;
  dark: boolean;
  theme: (on: boolean) => void;
}) {
  const [page, go] = useState<Page>("Overview");
  const [menu, toggle] = useState(false);
  const [panel, open] = useState<Panel | null>(null);
  const [toast, say] = useState("");
  const [query, search] = useState("");
  const [waiting, wait] = useState(false);
  const active = d.programs.filter((p) => p.active);
  const placements = d.students.filter((s) => s.placement);
  const visit = (next: Page) => {
    go(next);
    search("");
    toggle(false);
    window.scrollTo(0, 0);
  };
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => say(""), 5000);
    return () => clearTimeout(t);
  }, [toast]);
  async function refresh(message: string) {
    wait(true);
    try {
      await load();
      say(message);
    } catch {
      say("Could not reload records. Refresh before making further changes.");
    } finally {
      wait(false);
    }
  }
  const stats: [Page, string, number][] = [
    ["Students", "Students", d.students.length],
    ["Programs", "Active programs", active.length],
    ["Sections", "Sections", d.sections.length],
    ["Results", "Ready to publish", d.results.length],
  ];
  const counts = new Map<number, number>();
  for (const s of placements) {
    const id = s.placement.section;
    counts.set(id, (counts.get(id) || 0) + 1);
  }
  const distribution = d.programs
    .map((p) => ({
      program: p,
      count: d.sections
        .filter((g) => g.program_id === p.id)
        .reduce((n, g) => n + (counts.get(g.id) || 0), 0),
    }))
    .filter((x) => x.program.active || x.count)
    .sort((a, b) => b.count - a.count);
  const programs = d.programs.filter((p) =>
    matches(query, p.name, p.code, p.department),
  );
  const groups = d.sections.filter((g) =>
    matches(query, groupTitle(d, g), byId(d.programs, g.program_id)?.name),
  );
  const results = d.results.filter((r) => {
    const s = byId(d.students, r.student);
    return matches(
      query,
      s.name,
      s.number,
      r.subject,
      r.code,
      r.exam,
      groupTitle(d, byId(d.sections, r.section)),
    );
  });
  const admit = () => open({ title: "Admit student", action: "admit" });
  const addGroup = (program?: Program) =>
    open({ title: "Add section", action: "section", program });
  const searchBox = (
    <label className="query">
      <Search size={17} />
      <input
        type="search"
        aria-label={"Search " + page}
        placeholder={"Search " + page.toLowerCase()}
        value={query}
        onChange={(e) => search(e.target.value)}
      />
    </label>
  );
  const activity = (limit: number) => (
    <article>
      <div className="bar">
        <h2>My recent activity</h2>
        {limit < 30 && (
          <button className="link" onClick={() => visit("Activity")}>
            View all <ArrowRight size={15} />
          </button>
        )}
      </div>
      {d.activity.length ? (
        d.activity.slice(0, limit).map((event) => (
          <div className="event" key={event.id}>
            <History size={16} />
            <div>
              {event.action}
              <small>{pretty(event.created)}</small>
            </div>
          </div>
        ))
      ) : (
        <small>Your saved changes will appear here.</small>
      )}
    </article>
  );
  return (
    <div className="desk">
      {menu && <div className="overlay" onClick={() => toggle(false)} />}
      <aside className={menu ? "open" : ""}>
        <div className="logo">
          <GraduationCap size={32} /> UCMS
        </div>
        <small>Reception</small>
        {(Object.keys(pages) as Page[]).map((name) => {
          const Icon = pages[name];
          return (
            <button
              key={name}
              className={page === name ? "active" : ""}
              aria-current={page === name ? "page" : undefined}
              aria-label={name}
              aria-description={name === "Results" ? d.results.length + " ready to publish" : undefined}
              onClick={() => visit(name)}
            >
              <Icon size={18} />
              {name}
              {name === "Results" && !!d.results.length && (
                <span className="count">{d.results.length}</span>
              )}
            </button>
          );
        })}
        <button onClick={exit}>
          <LogOut size={18} />
          Sign out
        </button>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <div className="person grow">
            <Building2 size={19} />
            <b>{d.campus}</b>
          </div>
          <button
            aria-label="Refresh records"
            disabled={waiting}
            onClick={() => refresh("Records refreshed")}
          >
            <RefreshCw className={waiting ? "animate-spin" : ""} />
          </button>
          <button aria-label="Toggle theme" onClick={() => theme(!dark)}>
            {dark ? <Sun /> : <Moon />}
          </button>
          <div className="person">
            <span className="monogram tone0">{initials(d.name)}</span>
            <div className="identity">
              <b>{d.name}</b>
              <small>Receptionist</small>
            </div>
          </div>
        </header>
        <section>
          <div className="heading">
            <div>
              <h1>{page === "Overview" ? "Front desk" : page}</h1>
              <small>
                {page === "Overview"
                  ? new Date(d.today + "T12:00:00").toLocaleDateString(
                      "en-GB",
                      {
                        weekday: "long",
                        day: "numeric",
                        month: "long",
                        year: "numeric",
                      },
                    )
                  : {
                      Students:
                        "Select a student to edit, enroll, transfer or promote.",
                      Programs:
                        "Manage departments, study levels and program availability.",
                      Sections:
                        "Organize students by batch, academic year and level.",
                      Results:
                        "Only results approved by the chief appear here.",
                      Notices: "Send a campus announcement to active accounts.",
                      "Technical support": "Get help from campus IT.",
                      Activity: "Your latest 30 changes at this institution.",
                    }[page]}
              </small>
            </div>
            {(page === "Overview" || page === "Students") && (
              <Button onClick={admit}>
                <UserPlus size={17} />
                Admit student
              </Button>
            )}
            {page === "Programs" && (
              <Button
                onClick={() =>
                  open({ title: "Add program", action: "program" })
                }
              >
                <Plus size={17} />
                Add program
              </Button>
            )}
            {page === "Sections" && (
              <Button disabled={!active.length} onClick={() => addGroup()}>
                <Plus size={17} />
                Add section
              </Button>
            )}
          </div>
          {page === "Overview" && (
            <>
              <div className="stats">
                {stats.map(([tab, label, n]) => {
                  const Icon = pages[tab];
                  return (
                    <button key={tab} onClick={() => visit(tab)}>
                      <Icon />
                      <div>
                        <small>{label}</small>
                        <h2>{n}</h2>
                      </div>
                    </button>
                  );
                })}
              </div>
              <div className="workspace">
                <Directory d={d} compact open={open} visit={visit} />
                <div>
                  <article>
                    <div className="bar">
                      <h2>Enrollment by program</h2>
                      <button
                        className="link"
                        aria-label="Manage programs"
                        onClick={() => visit("Programs")}
                      >
                        <ArrowUpRight size={18} />
                      </button>
                    </div>
                    <div className="total">
                      <strong>{placements.length}</strong> enrolled{" "}
                      <span>·</span> {d.students.length - placements.length}{" "}
                      awaiting
                    </div>
                    {distribution
                      .slice(0, 6)
                      .map(({ program: p, count }, i) => (
                        <div className="distribution" key={p.id}>
                          <div className="bar">
                            <b>{p.code || p.name}</b>
                            <span>{count}</span>
                          </div>
                          <div className="track">
                            <div
                              className={"fill shade" + (i % 4)}
                              style={{
                                width:
                                  (100 * count) / (placements.length || 1) +
                                  "%",
                              }}
                            />
                          </div>
                        </div>
                      ))}
                  </article>
                  <article>
                    <h2>Quick actions</h2>
                    {(
                      [
                        ["Sections", "Manage sections"],
                        ["Results", "Publish results"],
                        ["Notices", "Send a notice"],
                      ] as [Page, string][]
                    ).map(([tab, label]) => {
                      const Icon = pages[tab];
                      return (
                        <button
                          className="shortcut"
                          key={tab}
                          onClick={() => visit(tab)}
                        >
                          <Icon size={17} />
                          {label}
                          <ChevronRight size={16} />
                        </button>
                      );
                    })}
                  </article>
                </div>
              </div>
              {!!d.activity.length && activity(3)}
            </>
          )}
          {page === "Students" && (
            <Directory d={d} compact={false} open={open} visit={visit} />
          )}
          {page === "Programs" && (
            <article>
              {searchBox}
              {programs.map((p) => (
                <div className="entry" key={p.id}>
                  <div>
                    <h3>
                      {p.name} {p.code && p.code !== p.name && " · " + p.code}
                    </h3>
                    <small>
                      {p.department} · {p.levels} {p.kind.toLowerCase()}s
                    </small>
                  </div>
                  <span
                    className={"tag " + (p.active ? "Ongoing" : "Completed")}
                  >
                    {p.active ? "Active" : p.archived ? "Archived" : "Inactive"}
                  </span>
                  <div className="actions">
                    {p.active && (
                      <button className="link" onClick={() => addGroup(p)}>
                        Add section
                      </button>
                    )}
                    {!p.archived && (
                      <button
                        className="secondary"
                        onClick={() =>
                          open({
                            action: "edit_program",
                            title: "Edit program",
                            program: p,
                          })
                        }
                      >
                        <Pencil size={14} />
                        Edit
                      </button>
                    )}
                    <button
                      className="secondary"
                      onClick={() =>
                        open({
                          action: "status",
                          program: p,
                          title:
                            (p.active
                              ? "Deactivate"
                              : p.archived
                                ? "Restore"
                                : "Activate") + " program",
                          state: p.active ? "Inactive" : "Active",
                        })
                      }
                    >
                      {p.active
                        ? "Deactivate"
                        : p.archived
                          ? "Restore"
                          : "Activate"}
                    </button>
                    {!p.archived && (
                      <button
                        className="secondary"
                        onClick={() =>
                          open({
                            action: "status",
                            program: p,
                            title: "Archive program",
                            state: "Archived",
                          })
                        }
                      >
                        Archive
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {!programs.length && (
                <small className="empty">No matching programs.</small>
              )}
            </article>
          )}
          {page === "Sections" && (
            <article>
              {searchBox}
              {!active.length && (
                <p>Activate or add a program before creating a section.</p>
              )}
              {groups.map((g) => {
                const subjects = d.courses.filter((c) => c.section_id === g.id);
                return (
                  <div className="entry" key={g.id}>
                    <div>
                      <h3>{groupTitle(d, g, false)}</h3>
                      <small>
                        Batch {g.batch} · Academic year {g.year}
                      </small>
                      <small>
                        {subjects.map((x) => x.name).join(", ") ||
                          "No active subjects"}
                      </small>
                    </div>
                    <span className="tag">
                      {counts.get(g.id) || 0} enrolled
                    </span>
                    {g.editable && (
                      <button
                        className="secondary"
                        onClick={() =>
                          open({
                            title: "Edit section",
                            action: "section",
                            section: g,
                          })
                        }
                      >
                        Edit
                      </button>
                    )}
                  </div>
                );
              })}
              {!groups.length && (
                <small className="empty">No matching sections.</small>
              )}
            </article>
          )}
          {page === "Results" && (
            <article>
              {searchBox}
              {results.map((r) => (
                <div className="entry" key={r.id}>
                  <StudentLabel s={byId(d.students, r.student)} />
                  <div>
                    <b>
                      {r.subject} · {r.exam}
                    </b>
                    <small>{groupTitle(d, byId(d.sections, r.section))}</small>
                  </div>
                  <b>{r.total}/100</b>
                  <Button
                    onClick={() =>
                      open({
                        title: "Publish result",
                        action: "advance",
                        result: r,
                      })
                    }
                  >
                    Publish
                  </Button>
                </div>
              ))}
              {!results.length && (
                <small className="empty">
                  {query
                    ? "No matching results."
                    : "No approved results waiting for publication."}
                </small>
              )}
            </article>
          )}
          {page === "Notices" && (
            <article>
              <h2>New notice</h2>
              <Form
                label="Send notice"
                submit={async (f) => {
                  if (
                    !window.confirm(
                      "Send this notice to the selected audience?",
                    )
                  )
                    return false;
                  f.set("action", "notice");
                  try {
                    const r = await request("office", f);
                    await refresh("Sent to " + r.count + " recipients");
                  } catch (e) {
                    say(e.message);
                    return false;
                  }
                }}
              >
                <label>
                  Audience
                  <select name="to" required defaultValue="">
                    <option value="">Select audience</option>
                    <option value="Student">Students</option>
                    <option value="Teacher">Teachers</option>
                    <option value="All">Students and teachers</option>
                  </select>
                </label>
                <label>
                  Message
                  <textarea required name="message" rows={6} maxLength={2000} />
                </label>
              </Form>
            </article>
          )}
          {page === "Activity" && activity(30)}
            {page === "Technical support" && <Support />}
        </section>
      </main>
      {panel && (
        <Dialog
          key={panel.action}
          d={d}
          panel={panel}
          open={open}
          saved={refresh}
        />
      )}
      {toast && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
    </div>
  );
}
