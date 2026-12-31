import React, { useState, useEffect, useRef } from "react";
import {
  ArrowRight,
  BookCheck,
  Building2,
  CheckCircle2,
  ChevronRight,
  DatabaseBackup,
  GraduationCap,
  Headset,
  History,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  Pencil,
  RefreshCw,
  Search,
  ShieldCheck,
  Sun,
  UserPlus,
  UserRoundCheck,
  UserRoundX,
  Users,
  X,
} from "lucide-react";
import { Button, Form, Input, pretty, request } from "./shared";
import { Case, Ticket } from "./support";
import "./reception.css";
import "./it.css";

type Account = {
  id: number;
  username: string;
  number: string;
  role: string;
  name: string;
  email: string;
  active: boolean;
  version: number;
  login: string | null;
};
type Result = {
  id: number;
  student: string;
  number: string;
  exam: string;
  subject: string;
  code: string;
};
type Backup = { id: number; count: number; created: string };
type Data = {
  campus: string;
  name: string;
  checked: string;
  local_mail: boolean;
  accounts: Account[];
  cases: Case[];
  results: Result[];
  backups: Backup[];
  activity: { id: number; action: string; created: string }[];
};
const pages = {
  Overview: LayoutDashboard,
  Accounts: Users,
  "Support tickets": Headset,
  Notices: Megaphone,
  Results: BookCheck,
  "System & backups": DatabaseBackup,
  Activity: History,
};
type Page = keyof typeof pages;
type Panel = {
  title: string;
  action: string;
  account?: Account;
  result?: Result;
  backup?: Backup;
};
type Send = (data: FormData) => Promise<boolean>;
const initials = (s: string) =>
  s
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => x[0])
    .join("")
    .toUpperCase();
const matches = (q: string, ...values: string[]) =>
  values.join(" ").toLowerCase().includes(q.trim().toLowerCase());

function AccountName({ a }: { a: Account }) {
  return (
    <div className="person">
      <span className={"monogram tone" + (a.id % 4)}>{initials(a.name)}</span>
      <div>
        <b>{a.name}</b>
        <small>
          {a.number} · {a.username}
        </small>
      </div>
    </div>
  );
}
function Status({ active }: { active: boolean }) {
  return (
    <span className={"tag " + (active ? "Ongoing" : "Completed")}>
      {active ? "Active" : "Disabled"}
    </span>
  );
}
function Query({
  label,
  value,
  change,
}: {
  label: string;
  value: string;
  change: (s: string) => void;
}) {
  return (
    <label className="query">
      <Search size={17} />
      <input
        type="search"
        aria-label={label}
        placeholder={label}
        value={value}
        onChange={(e) => change(e.target.value)}
      />
    </label>
  );
}
function Accounts({
  items,
  open,
  compact = false,
  visit,
  initial = "",
}: {
  items: Account[];
  open: (panel: Panel) => void;
  compact?: boolean;
  initial?: string;
  visit: () => void;
}) {
  const [q, search] = useState("");
  const [role, choose] = useState("");
  const [state, filter] = useState(initial === "All" ? "" : initial);
  const [offset, move] = useState(0);
  const list = items.filter(
    (a) =>
      (!role || a.role === role) &&
      (!state || a.active === (state === "Active")) &&
      matches(q, a.username, a.name, a.number, a.email),
  );
  const size = compact ? 6 : 15;
  const first = offset < list.length ? offset : 0;
  return (
    <article>
      <div className="bar">
        <h2>{compact ? "Recent accounts" : "Account directory"}</h2>
        {compact ? (
          <button className="link" onClick={visit}>
            View all <ArrowRight size={15} />
          </button>
        ) : (
          <small>{list.length} accounts</small>
        )}
      </div>
      <div className="filters">
        <Query
          label="Search by name, ID or email"
          value={q}
          change={(s) => {
            search(s);
            move(0);
          }}
        />
        {!compact && (
          <select
            aria-label="Filter by role"
            value={role}
            onChange={(e) => {
              choose(e.target.value);
              move(0);
            }}
          >
            <option value="">All roles</option>
            <option>Student</option>
            <option>Teacher</option>
          </select>
        )}
        <select
          aria-label="Filter by status"
          value={state}
          onChange={(e) => {
            filter(e.target.value);
            move(0);
          }}
        >
          <option value="">All statuses</option>
          <option>Active</option>
          <option>Disabled</option>
        </select>
      </div>
      <div className="account-row labels">
        <span>Account</span>
        <span>Role</span>
        <span>Status</span>
        <span />
      </div>
      {list.slice(first, first + size).map((a) => (
        <button
          key={a.id}
          className="account-row"
          aria-label={"Manage " + a.username}
          onClick={() =>
            open({ title: "Manage account", action: "manage", account: a })
          }
        >
          <AccountName a={a} />
          <span>{a.role}</span>
          <Status active={a.active} />
          <ChevronRight size={16} />
        </button>
      ))}
      {!list.length && <small className="empty">No matching accounts.</small>}
      {list.length > size && (
        <div className="bar mt-3">
          <button
            disabled={!first}
            className="link"
            onClick={() => move(first - size)}
          >
            Previous
          </button>
          <small>
            {first + 1}–{Math.min(list.length, first + size)} of {list.length}
          </small>
          <button
            disabled={first + size >= list.length}
            className="link"
            onClick={() => move(first + size)}
          >
            Next
          </button>
        </div>
      )}
    </article>
  );
}

function Modal({
  panel,
  open,
  send,
  error,
  local,
}: {
  panel: Panel;
  open: (panel: Panel | null) => void;
  send: Send;
  error: string;
  local: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const { title, action, account: a, result: r, backup: b } = panel;
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  const change = (title: string, action: string) =>
    open({ title, action, account: a });
  return (
    <dialog ref={ref} onCancel={() => open(null)} aria-labelledby="it-title">
      <div className="bar">
        <h2 id="it-title">{title}</h2>
        <button aria-label="Close" onClick={() => open(null)}>
          <X size={20} />
        </button>
      </div>
      {a && (
        <div className="hint">
          <div className="bar">
            <AccountName a={a} />
            <Status active={a.active} />
          </div>
          <p>
            {a.role} · {a.email || "No email on file"}
          </p>
          <small>
            {a.login
              ? "Last sign-in · " + pretty(a.login)
              : "No previous sign-in"}
          </small>
        </div>
      )}
      {action === "manage" ? (
        <>
          {a.active && (
            <>
              <button
                className="shortcut"
                disabled={!a.email}
                onClick={() => change("Send password reset", "reset")}
              >
                <KeyRound size={17} />
                Reset password
                <ChevronRight size={16} />
              </button>
              {!a.email && (
                <small>
                  A trusted administrator must register an email first.
                </small>
              )}
              <button
                className="shortcut"
                onClick={() => change("Change username", "rename")}
              >
                <Pencil size={17} />
                Change username
                <ChevronRight size={16} />
              </button>
              <button
                className="shortcut"
                onClick={() => change("End all sessions", "revoke")}
              >
                <LogOut size={17} />
                End all sessions
                <ChevronRight size={16} />
              </button>
            </>
          )}
          {a.active ? (
            <button
              className="shortcut danger"
              onClick={() => change("Disable account", "deactivate")}
            >
              <UserRoundX size={17} />
              Disable account
              <ChevronRight size={16} />
            </button>
          ) : (
            <button
              className="shortcut"
              onClick={() => change("Activate account", "activate")}
            >
              <UserRoundCheck size={17} />
              Activate account
              <ChevronRight size={16} />
            </button>
          )}
        </>
      ) : (
        <Form
          label={title}
          submit={(f) => {
            f.set("action", action);
            if (a) {
              f.set("id", String(a.id));
              f.set("version", String(a.version));
            }
            if (r || b) f.set("id", String((r || b).id));
            return send(f);
          }}
        >
          {action === "create_account" && (
            <>
              <label>
                Role
                <select required name="role" defaultValue="">
                  <option value="">Choose a role</option>
                  <option>Teacher</option>
                  <option>Student</option>
                </select>
              </label>
              <Input name="name" label="Full name" maxLength={150} />
              <div className="fields">
                <Input name="number" label="Account ID" maxLength={150} />
                <Input
                  name="username"
                  label="Username"
                  autoComplete="off"
                  maxLength={150}
                />
              </div>
              <Input
                name="email"
                type="email"
                label="Registered email"
                maxLength={254}
              />
              <small>
                Check the email carefully. The owner will receive a private
                setup link. Reception handles enrollment and coordinators assign
                teachers to subjects.
              </small>
            </>
          )}
          {action === "rename" && (
            <>
              <Input name="username" label="New username" maxLength={150} />
              <small>
                This ends existing sessions. The account ID, password and email
                stay the same.
              </small>
            </>
          )}
          {action === "reset" && (
            <p>
              Send a private, single-use link to <b>{a.email}</b>? It expires in
              30 minutes. The current password works until the owner changes it.
            </p>
          )}
          {local && ["create_account", "reset"].includes(action) && (
            <div className="hint">
              Local delivery is enabled. Open the newest message in{" "}
              <code>private/email</code> on this computer. No external email
              will be sent.
            </div>
          )}
          {action === "revoke" && (
            <p>
              Sign this user out on all devices? They can sign in again with
              their current password.
            </p>
          )}
          {action === "deactivate" && (
            <p>
              End all sessions and block sign-in until the account is activated
              again? Academic records will be kept.
            </p>
          )}
          {action === "activate" && (
            <p>
              Allow this account to sign in again? Previous sessions will stay
              signed out.
            </p>
          )}
          {r && (
            <>
              <b>
                {r.student} · {r.number}
              </b>
              <div>
                {r.subject} ({r.code}) · {r.exam}
              </div>
              <p>
                Release this approved result to the student and send a private
                notification? Publication cannot be undone here.
              </p>
            </>
          )}
          {action === "backup" && (
            <p>
              Save a private copy of the campus support queue, including
              conversations and ticket assignments?
            </p>
          )}
          {b && (
            <p>
              Recover missing tickets from the {pretty(b.created)} backup of{" "}
              {b.count} tickets? Existing conversations and account details will
              stay unchanged.
            </p>
          )}
        </Form>
      )}
      {error && <p role="alert">{error}</p>}
    </dialog>
  );
}
export function IT({
  data: d,
  load,
  exit,
  dark,
  theme,
}: {
  data: Data;
  load: () => Promise<void>;
  exit: () => void;
  dark: boolean;
  theme: (value: boolean) => void;
}) {
  const [page, go] = useState<Page>("Overview");
  const [panel, setPanel] = useState<Panel | null>(null);
  const [menu, toggle] = useState(false);
  const [q, search] = useState("");
  const [filter, choose] = useState("All");
  const [error, fail] = useState("");
  const [toast, say] = useState("");
  const [offline, unavailable] = useState(false);
  const [busy, wait] = useState(false);
  const [focus, select] = useState<number>();
  const pending = d.cases.filter((c) => c.status !== "Resolved");
  const active = d.accounts.filter((a) => a.active).length;
  const stats: [Page, string, number, typeof Users][] = [
    ["Accounts", "Active accounts", active, UserRoundCheck],
    ["Support tickets", "Open tickets", pending.length, Headset],
    ["Results", "Ready to publish", d.results.length, BookCheck],
    ["Accounts", "Disabled accounts", d.accounts.length - active, UserRoundX],
  ];
  function visit(p: Page, ticket?: number) {
    go(p);
    toggle(false);
    search("");
    choose("All");
    select(ticket);
    fail("");
    window.scrollTo(0, 0);
  }
  function open(next: Panel | null) {
    fail("");
    setPanel(next);
  }
  async function refresh() {
    wait(true);
    try {
      await load();
      unavailable(false);
    } catch {
      unavailable(true);
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    if (panel) return;
    const t = setInterval(refresh, 30000);
    return () => clearInterval(t);
  }, [panel]);
  useEffect(() => {
    if (!toast) return;
    const id = setTimeout(() => say(""), 5000);
    return () => clearTimeout(id);
  }, [toast]);
  const send: Send = async (f) => {
    fail("");
    try {
      const response = await request("office", f);
      open(null);
      say(response.message);
      await refresh();
      return true;
    } catch (e) {
      fail(e.message);
      return false;
    }
  };
  const tickets = d.cases.filter(
    (c) =>
      (filter === "All" ||
        (filter === "Mine"
          ? c.mine
          : filter === "Active"
            ? c.status !== "Resolved"
            : filter === c.status)) &&
      matches(q, c.subject, c.number, c.requester, String(c.id), c.category),
  );
  const results = d.results.filter((r) =>
    matches(q, r.subject, r.student, r.number, r.code, r.exam),
  );
  const activity = d.activity.filter((row) => matches(q, row.action));
  const headings: Record<Page, string> = {
    Overview: new Date(d.checked).toLocaleDateString("en-GB", {
      timeZone: "Asia/Kathmandu",
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }),
    Accounts:
      "Select a student or teacher to manage their login or send a password reset.",
    "Support tickets":
      "Review requests, assign work to yourself and reply privately.",
    Results:
      "Release results approved by the campus chief. Marks stay private.",
    Notices: "Send a campus update to active students and teachers.",
    "System & backups":
      "Check service availability and recover missing technical support tickets.",
    Activity: "Your most recent 50 actions at this institution.",
  };
  const health = (
    <article>
      <div className="bar">
        <h2>Service status</h2>
        <span className={"tag " + (offline ? "Cancelled" : "Ongoing")}>
          {offline ? "Check failed" : "Online"}
        </span>
      </div>
      <div className="service-line">
        <ShieldCheck size={18} />
        Portal and database <b>{offline ? "Unavailable" : "Connected"}</b>
      </div>
      <div className="service-line">
        <Megaphone size={18} />
        Email delivery{" "}
        <b>{d.local_mail ? "Local mailbox" : "SMTP configured"}</b>
      </div>
      <small>Last successful check · {pretty(d.checked)}</small>
    </article>
  );
  const queue = (
    <article>
      <div className="bar">
        <h2>Support queue</h2>
        <button className="link" onClick={() => visit("Support tickets")}>
          View all <ArrowRight size={15} />
        </button>
      </div>
      {pending.length ? (
        pending.slice(0, 4).map((c) => (
          <button
            key={c.id}
            className="shortcut"
            onClick={() => visit("Support tickets", c.id)}
          >
            <div className="text-left">
              <b>{c.subject}</b>
              <small>
                #{c.id} · {c.requester} · {c.priority}
              </small>
            </div>
            <ChevronRight size={16} />
          </button>
        ))
      ) : (
        <div className="clear-queue">
          <CheckCircle2 size={24} />
          <div>
            <b>No open tickets</b>
            <small>New requests appear here.</small>
          </div>
        </div>
      )}
    </article>
  );
  return (
    <div className="desk it">
      {menu && <div className="overlay" onClick={() => toggle(false)} />}
      <aside className={menu ? "open" : ""}>
        <div className="logo">
          <GraduationCap size={32} />
          UCMS
        </div>
        <small>IT specialist</small>
        {(Object.keys(pages) as Page[]).map((name) => {
          const Icon = pages[name];
          const count =
            name === "Support tickets"
              ? pending.length
              : name === "Results"
                ? d.results.length
                : 0;
          return (
            <button
              key={name}
              aria-label={name}
              aria-current={page === name ? "page" : undefined}
              className={page === name ? "active" : ""}
              onClick={() => visit(name)}
            >
              <Icon size={18} />
              {name}
              {!!count && <span className="count">{count}</span>}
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
            disabled={busy}
            onClick={refresh}
          >
            <RefreshCw className={busy ? "animate-spin" : ""} />
          </button>
          <button aria-label="Toggle theme" onClick={() => theme(!dark)}>
            {dark ? <Sun /> : <Moon />}
          </button>
          <div className="person">
            <span className="monogram tone0">
              {d.name.toLowerCase() === "it" ? "IT" : initials(d.name)}
            </span>
            <div className="identity">
              <b>{d.name.toLowerCase() === "it" ? "IT" : d.name}</b>
              <small>IT specialist</small>
            </div>
          </div>
        </header>
        <section>
          <div className="heading">
            <div>
              <h1>{page === "Overview" ? "IT service desk" : page}</h1>
              <small>{headings[page]}</small>
            </div>
            {["Overview", "Accounts"].includes(page) && (
              <Button
                onClick={() =>
                  open({ action: "create_account", title: "Create account" })
                }
              >
                <UserPlus size={17} />
                Create account
              </Button>
            )}
          </div>
          {offline && (
            <p role="alert">
              Records could not be refreshed. Check your connection and try
              again.
            </p>
          )}
          {!panel && error && <p role="alert">{error}</p>}
          {page === "Overview" && (
            <>
              <div className="stats">
                {stats.map(([tab, label, n, Icon]) => (
                  <button
                    key={label}
                    onClick={() => {
                      visit(tab);
                      if (tab === "Accounts")
                        choose(
                          label.startsWith("Disabled") ? "Disabled" : "Active",
                        );
                      if (tab === "Support tickets") choose("Active");
                    }}
                  >
                    <Icon />
                    <div>
                      <small>{label}</small>
                      <h2>{n}</h2>
                    </div>
                  </button>
                ))}
              </div>
              <div className="workspace">
                <Accounts
                  items={d.accounts}
                  compact
                  open={open}
                  visit={() => visit("Accounts")}
                />
                <div>
                  {queue}
                  {health}
                  <article>
                    <h2>Quick actions</h2>
                    <button
                      className="shortcut"
                      onClick={() => visit("Notices")}
                    >
                      <Megaphone size={17} />
                      Send a notice
                      <ChevronRight size={16} />
                    </button>
                    <button
                      className="shortcut"
                      onClick={() => visit("Results")}
                    >
                      <BookCheck size={17} />
                      Publish results
                      <ChevronRight size={16} />
                    </button>
                  </article>
                </div>
              </div>
            </>
          )}
          {page === "Accounts" && (
            <Accounts
              items={d.accounts}
              open={open}
              visit={() => visit("Accounts")}
              initial={filter}
            />
          )}
          {page === "Support tickets" && (
            <article>
              <div className="filters">
                <Query label="Search tickets" value={q} change={search} />
                <select
                  aria-label="Filter tickets"
                  value={filter}
                  onChange={(e) => choose(e.target.value)}
                >
                  <option value="All">All tickets</option>
                  <option value="Active">Unresolved</option>
                  <option>Open</option>
                  <option value="Working">In progress</option>
                  <option>Resolved</option>
                  <option value="Mine">Assigned to me</option>
                </select>
              </div>
              {tickets.map((c) => (
                <Ticket
                  key={c.id}
                  item={c}
                  staff
                  submit={send}
                  expanded={focus === c.id}
                />
              ))}
              {!tickets.length && (
                <small className="empty">No matching support tickets.</small>
              )}
            </article>
          )}
          {page === "Notices" && (
            <article>
              <h2>New notice</h2>
              <Form
                label="Send notice"
                submit={(f) => {
                  if (
                    !window.confirm(
                      "Send this notice to the selected campus audience?",
                    )
                  )
                    return false;
                  f.set("action", "notice");
                  return send(f);
                }}
              >
                <label>
                  Audience
                  <select required name="to" defaultValue="">
                    <option value="">Choose who receives this notice</option>
                    <option value="All">Students and teachers</option>
                    <option value="Student">Students</option>
                    <option value="Teacher">Teachers</option>
                  </select>
                </label>
                <label>
                  Message
                  <textarea required name="message" maxLength={2000} rows={6} />
                </label>
              </Form>
            </article>
          )}
          {page === "Results" && (
            <article>
              <Query
                label="Search approved results"
                value={q}
                change={search}
              />
              {results.map((r) => (
                <div className="entry" key={r.id}>
                  <div>
                    <b>{r.student}</b>
                    <small>{r.number}</small>
                  </div>
                  <div>
                    <b>
                      {r.subject} · {r.code}
                    </b>
                    <small>{r.exam}</small>
                  </div>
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
                  {q
                    ? "No matches."
                    : "No approved results waiting for publication."}
                </small>
              )}
            </article>
          )}
          {page === "System & backups" && (
            <div className="split">
              <article>
                <div className="bar">
                  <h2>Support backups</h2>
                  <Button
                    disabled={!d.cases.length}
                    onClick={() =>
                      open({ action: "backup", title: "Create backup" })
                    }
                  >
                    Create backup
                  </Button>
                </div>
                <p>
                  Copies cover this campus’s technical tickets only. Recovery
                  skips existing tickets and former users.
                </p>
                {!d.cases.length && (
                  <small>
                    At least one ticket is required to create a backup.
                  </small>
                )}
                {d.backups.map((b) => (
                  <div className="entry" key={b.id}>
                    <div>
                      <b>Backup #{b.id}</b>
                      <small>
                        {pretty(b.created)} · {b.count} tickets
                      </small>
                    </div>
                    <button
                      className="secondary"
                      onClick={() =>
                        open({
                          action: "restore",
                          title: "Restore missing tickets",
                          backup: b,
                        })
                      }
                    >
                      Restore
                    </button>
                  </div>
                ))}
                {!d.backups.length && (
                  <small className="empty">No backups yet.</small>
                )}
              </article>
              <div>
                {health}
                <article>
                  <h2>Email setup</h2>
                  <p>
                    {d.local_mail
                      ? "Development messages are saved under private/email on the server. Configure SMTP for external delivery."
                      : "SMTP is configured. Delivery to an external inbox depends on your mail service."}
                  </p>
                </article>
              </div>
            </div>
          )}
          {page === "Activity" && (
            <article>
              <Query label="Search activity" value={q} change={search} />
              {activity.map((a) => (
                <div className="event" key={a.id}>
                  <History size={16} />
                  <div>
                    {a.action}
                    <small>{pretty(a.created)}</small>
                  </div>
                </div>
              ))}
              {!activity.length && (
                <small className="empty">No matching actions.</small>
              )}
            </article>
          )}
        </section>
      </main>
      {panel && (
        <Modal
          key={panel.action}
          panel={panel}
          open={open}
          error={error}
          send={send}
          local={d.local_mail}
        />
      )}
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
