import { Coordinator } from "./coordinator";
import { Reception } from "./reception";
import { IT } from "./it";
import { Support } from "./support";
import { Office } from "./office";
import { teacherNav, teaching } from "./teacher";
import React, { useState as state, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  GraduationCap,
  CalendarDays,
  Clock3,
  Bell,
  Home,
  ClipboardList,
  ChartNoAxesCombined,
  FileText,
  FolderOpen,
  Menu,
  ArrowUpRight,
  LogOut,
  Moon,
  Settings,
  Users,
  MessagesSquare,
  Headset,
  UserRound,
  ChevronRight,
  CheckCheck,
  MapPin,
  Sun,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import NepaliDate from "nepali-date-converter";
import {
  Form,
  Button,
  Box,
  Row,
  File,
  Input,
  Attachment,
  request,
  day,
  at,
  pretty,
} from "./shared";
import "./style.css";
const nav: any = {
  Dashboard: Home,
  "Class routine": CalendarDays,
  Attendance: ChartNoAxesCombined,
  Assignments: ClipboardList,
  Subjects: BookOpen,
  "Study materials": FolderOpen,
  Examinations: FileText,
  Results: GraduationCap,
  Calendar: CalendarDays,
  "Academic team": Users,
  Notifications: Bell,
  Requests: MessagesSquare,
  "Technical support": Headset,
  Profile: UserRound,
  Settings: Settings,
};
const np = [
  "ड्यासबोर्ड",
  "कक्षा तालिका",
  "उपस्थिति",
  "गृहकार्य",
  "विषयहरू",
  "अध्ययन सामग्री",
  "परीक्षा",
  "नतिजा",
  "पात्रो",
  "शिक्षक तथा संयोजक",
  "सूचनाहरू",
  "अनुरोध",
  "प्राविधिक सहयोग",
  "प्रोफाइल",
  "सेटिङ",
];
const logo = (
  <div className="logo">
    <GraduationCap size={32} /> UCMS
  </div>
);
function Auth({ load }) {
  const q = new URLSearchParams(location.search);
  const [mode, set] = state(q.has("token") ? "reset" : "login"),
    [msg, say] = state("");
  return (
    <div className="login">
      {logo}
      <article>
        <h1>{mode === "login" ? "Welcome back" : "Reset password"}</h1>
        <small>Sign in with your institution account</small>
        <Form
          key={mode}
          label={
            mode === "login"
              ? "Sign in"
              : mode === "forgot"
                ? "Send link"
                : "Change password"
          }
          submit={async (d) => {
            d.set("action", mode);
            q.forEach((v, k) => d.set(k, v));
            try {
              let res = await request("auth", d);
              if (mode === "login") load();
              else {
                say(res.message);
                history.replaceState(null, "", "/");
                set("login");
              }
            } catch (e) {
              say(e.message);
              return false;
            }
          }}
        >
          {mode === "login" ? (
            <>
              <Input name="id" label="Username, ID or email" />
              <Input name="password" type="password" label="Password" />
              <label>
                <input type="checkbox" name="remember" /> Remember me
              </label>
            </>
          ) : mode === "forgot" ? (
            <Input name="email" label="Account email" type="email" />
          ) : (
            <Passwords />
          )}
        </Form>
        <button
          className="link"
          onClick={() => {
            history.replaceState(null, "", "/");
            set(mode === "login" ? "forgot" : "login");
          }}
        >
          {mode === "login" ? "Forgot password?" : "Back to sign in"}
        </button>
        <p role="status">{msg}</p>
      </article>
    </div>
  );
}
function Passwords() {
  return (
    <>
      <Input name="new_password1" label="New password" type="password" />
      <Input name="new_password2" label="Repeat password" type="password" />
    </>
  );
}
function App() {
  const [d, set] = state<any>(),
    [page, go] = state("Dashboard"),
    [time, clock] = state(Date.now()),
    [toast, say] = state(""),
    [menu, toggle] = state(false);
  const [dark, theme] = state(localStorage.dark === "true"),
    [lang, language] = state(localStorage.lang === "np"),
    [bs, calendar] = state(localStorage.bs === "true");
  const [filter, choose] = state("Week"),
    [subject, pick] = state(""),
    [month, move] = state(day(time).slice(0, 7));
  const [group, select] = state(0);
  const role = d?.profile.role.toLowerCase();
  async function load() {
    const info = await request("auth");
    if (!info.signed) return set(null);
    const me = await request("me");
    if (me.role === "coordinator")
      return set({
        profile: { role: "Coordinator" },
        coordinator: await request("coordinator"),
      });
    if (!["student", "teacher"].includes(me.role))
      return set({
        profile: { role: "Office" },
        office: await request("office"),
      });
    set(await request(me.role + "/dashboard"));
  }
  useEffect(() => {
    load().catch((e) => say(e.message));
    let id = setInterval(() => clock(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    if (!role || role === "office") return;
    const ws = new WebSocket(
      (location.protocol === "https:" ? "wss:" : "ws:") +
        "//" +
        location.host +
        "/ws/",
    );
    ws.onmessage = () => load().catch(() => {});
    const id = setInterval(() => load().catch(() => {}), 45000);
    return () => {
      ws.close();
      clearInterval(id);
    };
  }, [role]);
  useEffect(() => {
    localStorage.dark = dark;
    localStorage.lang = lang ? "np" : "en";
    localStorage.bs = bs;
    document.body.className = dark ? "dark" : "";
  }, [dark, lang, bs]);
  useEffect(() => {
    if (!toast) return;
    let t = setTimeout(() => say(""), 4500);
    return () => clearTimeout(t);
  }, [toast]);
  if (d === undefined)
    return <div className="login">{toast || "Opening UCMS…"}</div>;
  if (!d) return <Auth load={load} />;
  async function exit() {
    let form = new FormData();
    form.set("action", "logout");
    await request("auth", form);
    location.href = "/";
  }
  if (role === "coordinator")
    return (
      <Coordinator data={d.coordinator} {...{ load, exit, dark, theme }} />
    );
  if (d.office?.role === "Receptionist")
    return <Reception data={d.office} {...{ load, exit, dark, theme }} />;
  if (d.office?.role === "IT")
    return <IT data={d.office} {...{ load, exit, dark, theme }} />;
  if (role === "office") return <Office o={d.office} load={load} exit={exit} />;
  const submit =
    (path: string) =>
    async (form = new FormData()) => {
      try {
        await request(role + "/" + path, form);
        await load();
        say("Saved successfully");
        return true;
      } catch (e) {
        say(e.message);
        return false;
      }
    };
  const p = d.profile,
    today = day(time),
    tmr = day(time + 86400000),
    unread = d.notifications.filter((x) => !x.read).length;
  const status = (x) =>
    x.cancelled
      ? "Cancelled"
      : Date.parse(x.end) <= time
        ? "Completed"
        : Date.parse(x.start) <= time
          ? "Ongoing"
          : x.updated
            ? "Rescheduled"
            : "Upcoming";
  const next = d.routine.find(
    (x) => !x.cancelled && Date.parse(x.start) > time,
  );
  const todayClasses = d.routine.filter((x) => day(x.start) === today);
  const remain = next ? Math.ceil((Date.parse(next.start) - time) / 1000) : 0;
  const countdown = [
    Math.floor(remain / 3600),
    Math.floor(remain / 60) % 60,
    remain % 60,
  ]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
  const pending = d.assignments.filter(
    (x) => !["Submitted", "Evaluated"].includes(x.history[0]?.state),
  );
  const att = d.attendance.overall;
  const visit = (name) => {
    go(name);
    toggle(false);
    pick("");
    window.scrollTo(0, 0);
  };
  const link = (name) => (
    <button className="link" onClick={() => visit(name)}>
      View all <ArrowUpRight size={15} />
    </button>
  );
  const lesson = (x) => (
    <div className="lesson" key={x.id}>
      <div>
        <b>{at(x.start)}</b>
        <small>{at(x.end)}</small>
      </div>
      <div>
        <b>{x.subject}</b>
        <small>
          {role === "teacher" ? x.group : x.teacher} · {x.room} · {x.kind}
        </small>
        {x.instructions && <small>{x.instructions}</small>}
        {x.link && !x.cancelled && <a href={x.link}>Join class</a>}
      </div>
      <span className={"tag " + status(x)}>{status(x)}</span>
    </div>
  );
  const notice = (x) => (
    <Row key={x.id} title={x.message} detail={pretty(x.created)}>
      {!x.read && (
        <button
          title="Mark read"
          onClick={() => submit("notifications/" + x.id + "/read")()}
        >
          <CheckCheck size={18} />
        </button>
      )}
    </Row>
  );
  const person = (x) =>
    x && (
      <Row
        key={x.id}
        title={x.name}
        detail={x.title + " · " + x.email + " · " + x.office}
      >
        {x.avatar && <img src={x.avatar} width="56" />}
      </Row>
    );
  const gpa = (rows) =>
    rows.length
      ? (
          rows.reduce((n, x) => n + x.gp * x.credits, 0) /
          rows.reduce((n, x) => n + x.credits, 0)
        ).toFixed(2)
      : "—";
  const current = d.results.filter((x) => x.term === d.enrollment?.label);
  const chart = (items, key) => (
    <div style={{ height: 185 }}>
      <ResponsiveContainer>
        <BarChart data={items}>
          <XAxis dataKey="code" fontSize={11} />
          <YAxis width={30} fontSize={11} domain={[0, 100]} />
          <Tooltip />
          <Bar
            dataKey={key}
            fill="#7560de"
            radius={[6, 6, 0, 0]}
            maxBarSize={50}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
  const attendanceChart = chart(
    d.subjects.map((c) => ({
      code: c.code,
      attendance: d.attendance.subjects[c.id]?.percent,
    })),
    "attendance",
  );
  const navItems = Object.entries(
    role === "teacher"
      ? {
          Dashboard: Home,
          "Class routine": CalendarDays,
          ...teacherNav,
          Notifications: Bell,
          Requests: MessagesSquare,
          "Technical support": Headset,
          Profile: UserRound,
          Settings: Settings,
        }
      : nav,
  );
  const display = (key) =>
    lang ? np[Object.keys(nav).indexOf(key)] || key : key;
  const dateText = (t) =>
    bs && day(t) >= "1945-01-01" && day(t) < "2043-01-01"
      ? new NepaliDate(new Date(day(t) + "T12:00:00")).format("DD MMMM YYYY") +
        " BS"
      : new Date(t).toLocaleDateString(lang ? "ne-NP" : "en-GB", {
          timeZone: "Asia/Kathmandu",
          weekday: "long",
          day: "numeric",
          month: "long",
          year: "numeric",
        });
  const filelink = (name) => (
    <a href={"/api/export/" + name}>Download {name}</a>
  );
  const chosen = d.routine.filter((x) =>
    filter === "Today"
      ? day(x.start) === today
      : filter === "Tomorrow"
        ? day(x.start) === tmr
        : filter === "Week"
          ? day(x.start) >= today && day(x.start) < day(time + 7 * 86400000)
          : filter === "Month"
            ? day(x.start).startsWith(month)
            : status(x) === filter,
  );
  const dates = [...new Set<string>(chosen.map((x) => day(x.start)))];
  const cal = [
    ...d.events,
    ...d.routine
      .filter((x) => !x.cancelled)
      .map((x) => ({
        title: x.subject + " · " + at(x.start),
        day: day(x.start),
      })),
    ...d.examinations
      .filter((x) => !x.cancelled)
      .map((x) => ({ title: "Exam · " + x.subject, day: day(x.start) })),
    ...d.assignments.map((x) => ({
      title: "Due · " + x.title,
      day: day(x.due),
    })),
  ]
    .filter((x) => x.day.startsWith(month))
    .sort((a, b) => a.day.localeCompare(b.day));
  const monthInput = (
    <input
      aria-label="Select month"
      type="month"
      value={month}
      onChange={(e) => move(e.target.value)}
    />
  );
  const material = (x) => (
    <Row key={x.id} title={x.title} detail={x.subject}>
      <Attachment href={x.file} />
      {x.url && <a href={x.url}>Open resource</a>}
    </Row>
  );
  const ticket = (path, id) => (
    <details>
      <summary>Request correction</summary>
      <Form submit={submit(path)}>
        <input type="hidden" name="id" value={id} />
        <Input name="message" label="Reason" />
      </Form>
    </details>
  );
  const duty = (
    <Box name="Coordinator tasks">
      {d.duties.map((x) => (
        <Row
          key={x.id}
          title={x.text}
          detail={[
            x.subject,
            x.priority,
            x.due ? "Due " + pretty(x.due) : "",
            x.finished
              ? "Completed"
              : x.reply
                ? "Submitted"
                : x.due && Date.parse(x.due) < time
                  ? "Overdue"
                  : "Pending",
            x.reply,
            x.feedback && "Feedback · " + x.feedback,
          ]
            .filter(Boolean)
            .join(" · ")}
        >
          <Attachment href={x.file} />
          {!x.reply && (
            <Form label="Respond" submit={submit("duty")}>
              <input type="hidden" name="id" value={x.id} />
              <Input name="reply" label="Response" />
            </Form>
          )}
        </Row>
      ))}
    </Box>
  );
  const assignment = (x) => {
    const latest = x.history[0],
      can = !latest || ["Draft", "Returned"].includes(latest.state),
      late = Date.parse(x.due) < time;
    return (
      <Box
        key={x.id}
        name={x.title}
        link={
          <span className="tag">
            {late && can ? "Overdue" : latest?.state || "Pending"}
          </span>
        }
      >
        <small>
          {x.subject} · {x.teacher} · {x.marks} marks
        </small>
        <p>{x.body}</p>
        <b>Due {pretty(x.due)}</b> <Attachment href={x.file} />
        {can && !late && (
          <Form
            key={latest?.id || 0}
            submit={submit("assignments/" + x.id + "/submit")}
            label="Submit work"
          >
            <label>
              Answer
              <textarea name="answer" defaultValue={latest?.answer} />
            </label>
            <File />
            <button className="link" name="draft">
              Save draft
            </button>
          </Form>
        )}
        {x.history.map((h) => (
          <Row
            key={h.id}
            title={h.state + " · " + pretty(h.created)}
            detail={h.answer}
          >
            <Attachment href={h.file} />
            <b>
              {h.score != null ? h.score + "/" + x.marks : ""} {h.feedback}
            </b>
          </Row>
        ))}
      </Box>
    );
  };
  const panels: any = {
    "Technical support": <Support />,
    Dashboard: (
      <>
        <div className="welcome">
          <div>
            <small>{d.enrollment?.label || p.campus}</small>
            <h1>
              {lang ? "नमस्ते" : "Welcome back"}, {p.name.split(" ")[0]}
            </h1>
            <p>
              {next
                ? "Next class · " + next.subject + " · " + next.room
                : "No upcoming classes"}
            </p>
            {next && <b>{pretty(next.start)}</b>}
          </div>
          {next && (
            <div className="timer">
              <small>STARTS IN</small>
              {countdown}
            </div>
          )}
        </div>
        <div className="stats">
          {[
            [
              "Attendance",
              (att.percent ?? "—") + (att.total ? "%" : ""),
              ChartNoAxesCombined,
              "Attendance",
            ],
            [
              "Classes today",
              todayClasses.filter((x) => !x.cancelled).length,
              CalendarDays,
              "Class routine",
            ],
            ["Pending work", pending.length, ClipboardList, "Assignments"],
            ["Current GPA", gpa(current), GraduationCap, "Results"],
          ].map(([k, v, I, key]: any) => (
            <button key={k} onClick={() => visit(key)}>
              <I size={20} />
              <div>
                <small>{k}</small>
                <h2>{v}</h2>
              </div>
            </button>
          ))}
        </div>
        <div className="week">
          {Array.from({ length: 7 }, (_, i) => time + 86400000 * i).map((t) => (
            <button
              key={day(t)}
              onClick={() => {
                choose("Week");
                visit("Class routine");
              }}
            >
              <small>
                {new Date(t).toLocaleDateString(lang ? "ne-NP" : "en-GB", {
                  timeZone: "Asia/Kathmandu",
                  weekday: "short",
                  day: "numeric",
                })}
              </small>
              <b>
                {
                  d.routine.filter(
                    (x) => day(x.start) === day(t) && !x.cancelled,
                  ).length
                }{" "}
                classes
              </b>
            </button>
          ))}
        </div>
        <div className="split">
          <div>
            <Box name="Today’s classes" link={link("Class routine")}>
              {todayClasses.map(lesson)}
            </Box>
            <Box name="Attendance by subject">{attendanceChart}</Box>
            <Box name="Recent results" link={link("Results")}>
              {current.slice(0, 4).map((x) => (
                <Row key={x.id} title={x.subject} detail={x.exam}>
                  {x.total}/100
                </Row>
              ))}
            </Box>
            {person(d.coordinator) && (
              <Box name="My coordinator">{person(d.coordinator)}</Box>
            )}
          </div>
          <div>
            <Box name="Assignments" link={link("Assignments")}>
              {pending.slice(0, 4).map((x) => (
                <Row key={x.id} title={x.title} detail={"Due " + pretty(x.due)}>
                  <Clock3 size={16} />
                </Row>
              ))}
            </Box>
            <Box name="Next exams" link={link("Examinations")}>
              {d.examinations
                .filter((x) => !x.cancelled && Date.parse(x.start) > time)
                .slice(0, 2)
                .map((x) => (
                  <Row key={x.id} title={x.subject} detail={pretty(x.start)} />
                ))}
            </Box>
            <Box name="Latest updates" link={link("Notifications")}>
              {d.notifications.slice(0, 4).map(notice)}
            </Box>
          </div>
        </div>
      </>
    ),
    "Class routine": (
      <>
        <div className="tools">
          {[
            "Today",
            "Tomorrow",
            "Week",
            "Month",
            "Upcoming",
            "Ongoing",
            "Completed",
            "Cancelled",
            "Rescheduled",
          ].map((k) => (
            <button
              key={k}
              className={filter === k ? "active" : ""}
              onClick={() => choose(k)}
            >
              {k}
            </button>
          ))}
          {filter === "Month" && monthInput}
          {filelink("routine.pdf")}
          {filelink("routine.ics")}
        </div>
        {dates.length ? (
          dates.map((k) => (
            <Box key={k} name={dateText(k + "T12:00Z")}>
              {chosen.filter((x) => day(x.start) === k).map(lesson)}
            </Box>
          ))
        ) : (
          <Box name="No classes in this view" />
        )}
      </>
    ),
    Attendance: (
      <>
        <Box
          name={"Attendance · " + (att.percent ?? "—") + "%"}
          link={filelink("attendance.pdf")}
        >
          <p>
            {att.attended} of {att.total} eligible sessions · {att.Absent}{" "}
            absent · {att.Late} late · {att.Leave} on leave
          </p>
          {attendanceChart}
          {d.subjects.map((c) => {
            let s = d.attendance.subjects[c.id];
            return (
              <Row
                key={c.id}
                title={c.title}
                detail={
                  s.attended +
                  "/" +
                  s.total +
                  " attended · " +
                  (s.needed ?? "—") +
                  " more consecutive sessions needed for " +
                  p.threshold +
                  "%"
                }
              >
                <progress max="100" value={s.percent || 0} />
                <b>{s.percent ?? "—"}%</b>
              </Row>
            );
          })}
        </Box>
        <Box name="Attendance calendar" link={monthInput}>
          {d.attendance.records
            .filter((x) => day(x.start).startsWith(month))
            .map((x) => (
              <Row
                key={x.id}
                title={x.subject + " · " + x.state}
                detail={pretty(x.start)}
              >
                {ticket("attendance/corrections", x.id)}
              </Row>
            ))}
        </Box>
      </>
    ),
    Assignments: (
      <>
        {duty}
        {d.assignments.map(assignment)}
      </>
    ),
    Subjects: (
      <>
        {d.subjects.map((x) => (
          <Box
            key={x.id}
            name={x.code + " · " + x.title}
            link={
              <button
                className="link"
                onClick={() => pick(subject === x.code ? "" : x.code)}
              >
                Details <ChevronRight size={16} />
              </button>
            }
          >
            <small>
              {x.credits} credits · {x.theory}h theory · {x.lab}h practical ·{" "}
              {x.teacher.name}
            </small>
            {subject === x.code && (
              <>
                <p>{x.syllabus}</p>Attendance{" "}
                {d.attendance.subjects[x.id].percent ?? "—"}%
                {d.materials.filter((m) => m.course === x.id).map(material)}
                {d.assignments.filter((w) => w.course === x.id).map(assignment)}
                {d.examinations
                  .filter((e) => e.course === x.id)
                  .map((e) => (
                    <p key={e.id}>Exam · {pretty(e.start)}</p>
                  ))}
              </>
            )}
          </Box>
        ))}
      </>
    ),
    "Study materials": <Box name="Resources">{d.materials.map(material)}</Box>,
    Examinations: (
      <Box name="Exam schedule">
        {d.examinations.map((x) => (
          <Row
            key={x.id}
            title={x.subject + " · " + pretty(x.start) + " – " + at(x.end)}
            detail={x.room + " · " + x.instructions}
          >
            {x.cancelled
              ? "Cancelled"
              : Date.parse(x.start) > time
                ? Math.ceil((Date.parse(x.start) - time) / 86400000) +
                  " days left"
                : status(x)}
          </Row>
        ))}
      </Box>
    ),
    Results: (
      <Box
        name={"GPA " + gpa(current) + " · CGPA " + gpa(d.results)}
        link={filelink("results.pdf")}
      >
        {chart(d.results, "total")}
        {d.results.map((x) => (
          <Row
            key={x.id}
            title={x.code + " · " + x.subject + " · " + x.exam}
            detail={
              x.term +
              " · Internal " +
              x.internal +
              " · External " +
              x.external +
              " · Practical " +
              x.practical
            }
          >
            <b>
              {x.total}/100 · {x.grade} · {x.gp} · {x.gp ? "Pass" : "Fail"}
            </b>
            {ticket("results/corrections", x.id)}
          </Row>
        ))}
      </Box>
    ),
    Calendar: (
      <Box name="Monthly agenda" link={monthInput}>
        <div className="month">
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((k) => (
            <b key={k}>{k}</b>
          ))}
          {month &&
            Array.from(
              {
                length: new Date(
                  Number(month.slice(0, 4)),
                  Number(month.slice(5)),
                  0,
                ).getDate(),
              },
              (_, i) => {
                const date = month + "-" + String(i + 1).padStart(2, "0");
                const count = cal.filter((x) => x.day === date).length;
                return (
                  <div
                    key={date}
                    style={
                      !i
                        ? {
                            gridColumnStart:
                              new Date(date + "T12:00").getDay() + 1,
                          }
                        : {}
                    }
                    className={date === today ? "tag" : ""}
                  >
                    {bs && date >= "1945-01-01" && date < "2043-01-01"
                      ? new NepaliDate(new Date(date + "T12:00")).format("DD")
                      : i + 1}
                    <small>{count ? count + " events" : ""}</small>
                  </div>
                );
              },
            )}
        </div>
        {cal.map((x, i) => (
          <Row key={i} title={x.title} detail={dateText(x.day + "T12:00Z")} />
        ))}
      </Box>
    ),
    "Academic team": (
      <>
        <Box name="Coordinator">{person(d.coordinator)}</Box>
        <Box name="Teaching team">{d.teachers.map(person)}</Box>
      </>
    ),
    Notifications: (
      <Box
        name={unread + " unread"}
        link={
          <button
            className="link"
            onClick={() => submit("notifications/read-all")()}
          >
            Mark all read
          </button>
        }
      >
        {d.notifications.map(notice)}
      </Box>
    ),
    Profile: (
      <>
        <Box name={p.name}>
          {p.avatar && <img width={80} src={p.avatar} />}
          <p>
            {p.number} · {p.email} · {p.campus} · {p.university}
          </p>
          <p>
            {p.dob} {p.gender}
          </p>
          {d.enrollment && (
            <p>
              {d.enrollment.department} · {d.enrollment.label} · Roll{" "}
              {d.enrollment.roll} · Enrolled {d.enrollment.since}
            </p>
          )}
          <Form submit={submit("profile")}>
            <Input
              type="file"
              accept="image/jpeg,image/png"
              label="Photo"
              name="file"
              required={false}
            />
            {["phone", "address", "emergency"].map((k) => (
              <Input
                key={k}
                name={k}
                label={k}
                defaultValue={p[k]}
                required={false}
              />
            ))}
          </Form>
        </Box>
        <Box name="Academic history">
          {d.history.map((x) => (
            <details key={x.term}>
              <summary>
                {x.term} · {x.since}
              </summary>
              {x.attendance.map((a, i) => (
                <p key={i}>
                  {pretty(a.session__start)} · {a.session__course__name} ·{" "}
                  {a.state}
                </p>
              ))}
            </details>
          ))}
        </Box>
      </>
    ),
    Requests: (
      <>
        <Box name="Apply for leave">
          <Form submit={submit("leave")}>
            <Input type="date" name="start" label="From" />
            <Input type="date" name="end" label="To" />
            <Input name="message" label="Reason" />
            <File />
          </Form>
        </Box>
        <Box name="Private complaint or feedback">
          <Form submit={submit("complaints")}>
            <Input name="message" label="Describe your concern" />
          </Form>
        </Box>
        <Box name="Request history">
          {d.requests.map((x) => (
            <Row
              key={x.id}
              title={x.kind + " · " + x.status}
              detail={x.message + " " + x.response}
            />
          ))}
        </Box>
      </>
    ),
    Settings: (
      <>
        <Box name="Preferences">
          <label>
            <input
              type="checkbox"
              checked={lang}
              onChange={() => language(!lang)}
            />{" "}
            Nepali navigation
          </label>
          <label>
            <input
              type="checkbox"
              checked={bs}
              onChange={() => calendar(!bs)}
            />{" "}
            BS calendar headings
          </label>
          <Form
            submit={submit("preferences")}
            key={JSON.stringify(p.reminders) + p.emails}
          >
            {[30, 15, 5].map((n) => (
              <label key={n}>
                <input
                  type="checkbox"
                  name="minutes"
                  value={n}
                  defaultChecked={p.reminders.includes(n)}
                />{" "}
                {n} minutes before class
              </label>
            ))}
            <label>
              <input type="checkbox" name="email" defaultChecked={p.emails} />{" "}
              Email alerts
            </label>
          </Form>
          {p.vapid && (
            <button
              className="link"
              onClick={async () => {
                try {
                  await navigator.serviceWorker.register("/sw.js");
                  let reg = await navigator.serviceWorker.ready;
                  let sub = p.push
                    ? {}
                    : await reg.pushManager.subscribe({
                        userVisibleOnly: true,
                        applicationServerKey: p.vapid,
                      });
                  let f = new FormData();
                  f.set("subscription", JSON.stringify(sub));
                  await submit("push")(f);
                } catch {
                  say("Browser notification permission unavailable");
                }
              }}
            >
              {p.push ? "Disable" : "Enable"} push
            </button>
          )}
        </Box>
        <Box name="Change password">
          <Form submit={submit("password")}>
            <Input
              type="password"
              name="old_password"
              label="Current password"
            />
            <Passwords />
          </Form>
        </Box>
        <Box name="Recent sign-ins">
          {p.logins.map((x) => (
            <p key={x}>{pretty(x)}</p>
          ))}
        </Box>
      </>
    ),
  };
  if (role === "teacher")
    Object.assign(
      panels,
      teaching({
        d,
        submit,
        group,
        select,
        duty,
        material,
        lesson,
        today,
        link,
        next,
        countdown,
        att,
        notice,
        role,
      }),
    );
  return (
    <>
      <aside className={menu ? "open" : ""}>
        {logo}
        <small>{p.role} portal</small>
        {navItems.map(([key, Icon]: any) => (
          <button
            key={key}
            onClick={() => visit(key)}
            className={page === key ? "active" : ""}
          >
            <Icon size={17} />
            {display(key)}
          </button>
        ))}
        <button onClick={exit}>
          <LogOut size={17} />
          Sign out
        </button>
      </aside>
      {menu && <button className="overlay" onClick={() => toggle(false)} />}
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <b>{p.campus}</b>
          <div className="flex-1" />
          <button title="Theme" onClick={() => theme(!dark)}>
            {dark ? <Sun /> : <Moon />}
          </button>
          <button
            title="Inbox"
            className="relative"
            onClick={() => visit("Notifications")}
          >
            <Bell />
            {unread > 0 && <sup>{unread}</sup>}
          </button>
          <button className="avatar" onClick={() => visit("Profile")}>
            {p.avatar ? <img src={p.avatar} /> : p.name[0]}
          </button>
        </header>
        <section>
          <div className="heading">
            <h1>{display(page)}</h1>
            <small>
              {dateText(time)} · {at(time)} NPT
            </small>
          </div>
          <div key={page}>{panels[page]}</div>
        </section>
      </main>
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
