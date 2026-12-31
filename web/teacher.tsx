import React from "react";
import {
  Users,
  CalendarDays,
  ClipboardList,
  GraduationCap,
  FileText,
  BookOpen,
  ChartNoAxesCombined,
  FolderOpen,
  MessagesSquare,
} from "lucide-react";
import { Box, Form, Input, File, Row, Attachment, pretty, day } from "./shared";
export const teacherNav = {
  Classes: BookOpen,
  Students: Users,
  "Take attendance": ClipboardList,
  "My attendance": ChartNoAxesCombined,
  Assignments: FileText,
  "Study materials": FolderOpen,
  "Exam marks": GraduationCap,
  "Coordinator tasks": MessagesSquare,
  Reports: ChartNoAxesCombined,
};
export function teaching({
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
}) {
  const g = d.groups.find((x) => x.id === group) || d.groups[0];
  if (!g) return { Dashboard: <Box name="No active teaching assignments" /> };
  const pick = (
    <div className="tools">
      <label>
        Teaching assignment
        <select value={g.id} onChange={(e) => select(Number(e.target.value))}>
          {d.groups.map((x) => (
            <option key={x.id} value={x.id}>
              {x.title}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
  const course = <input type="hidden" name="course" value={g.id} />;
  const roster = (
    <label>
      Student
      <select name="student" required>
        {g.students.map((x) => (
          <option key={x.id} value={x.id}>
            {x.roll} · {x.name}
          </option>
        ))}
      </select>
    </label>
  );
  const schedule = d.routine.filter((x) => x.course === g.id && !x.cancelled);
  const past = schedule
    .filter((x) => Date.parse(x.start) <= Date.now())
    .reverse();
  const upcoming = schedule.filter((x) => Date.parse(x.start) > Date.now());
  const reviews = d.reviews.filter((x) => x.course === g.id);
  const sessions = d.routine.filter(
    (x) => day(x.start) === today && !x.cancelled,
  );
  const reports = (
    <Box name="Class report">
      {g.students.map((s) => (
        <Row
          key={s.id}
          title={s.name + " · Roll " + s.roll}
          detail={
            s.history.filter((a) => a.state === "Present").length +
            " present / " +
            s.history.length +
            " recorded"
          }
        >
          {s.marks.map((m) => (
            <span key={m.exam}>
              {m.exam} · {m.internal + m.external + m.practical}/100 · {m.state}
            </span>
          ))}
        </Row>
      ))}
    </Box>
  );
  return {
    Dashboard: (
      <>
        <div className="welcome">
          <div>
            <small>{d.groups.length} teaching assignments</small>
            <h1>Welcome back, {d.profile.name}</h1>
            <p>
              {next
                ? next.subject + " · " + next.group + " · " + next.room
                : "No upcoming classes"}
            </p>
          </div>
          {next && (
            <div className="timer">
              <small>NEXT SESSION</small>
              {countdown}
            </div>
          )}
        </div>
        <div className="split">
          <div>
            <Box name="Teaching today" link={link("Class routine")}>
              {sessions.map(lesson)}
            </Box>
            <Box name="My classes" link={link("Students")}>
              {d.groups.map((x) => (
                <Row
                  key={x.id}
                  title={x.title}
                  detail={x.students.length + " enrolled"}
                />
              ))}
            </Box>
          </div>
          <div>
            <Box name="To evaluate" link={link("Assignments")}>
              {d.reviews
                .filter((x) => x.state === "Submitted")
                .map((x) => (
                  <Row key={x.id} title={x.work} detail={x.student} />
                ))}
            </Box>
            {duty}
            <Box name="Latest updates">
              {d.notifications.slice(0, 3).map(notice)}
            </Box>
          </div>
        </div>
      </>
    ),
    Classes: (
      <>
        {pick}
        <Box name="Request a schedule change">
          <Form submit={submit("reschedule")} label="Request change">
            <label>
              Upcoming class
              <select name="id" required>
                {upcoming.map((x) => (
                  <option key={x.id} value={x.id}>
                    {pretty(x.start)}
                  </option>
                ))}
              </select>
            </label>
            <Input name="message" label="Proposed time and reason" />
          </Form>
        </Box>
        {upcoming.map((x) => (
          <Box key={x.id} name={pretty(x.start)}>
            {lesson(x)}
          </Box>
        ))}
      </>
    ),
    Students: (
      <>
        {pick}
        <Box name="Registered students">
          {g.students.map((s) => (
            <Row key={s.id} title={s.name} detail={"Roll " + s.roll} />
          ))}
        </Box>
      </>
    ),
    "Take attendance": (
      <>
        {pick}
        <Box name="Record or correct attendance">
          {past.length ? (
            <Form label="Save attendance" submit={submit("record")}>
              {course}
              <label>
                Session
                <select name="session">
                  {past.map((x) => (
                    <option key={x.id} value={x.id}>
                      {pretty(x.start)}
                    </option>
                  ))}
                </select>
              </label>
              {roster}
              <label>
                Status
                <select name="state">
                  {["Present", "Absent", "Late", "Leave"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
            </Form>
          ) : (
            <p>No sessions yet</p>
          )}
        </Box>
        <Box name="Session history">
          {past.map((x) => (
            <Row
              key={x.id}
              title={pretty(x.start)}
              detail={g.students
                .map(
                  (s) =>
                    s.name +
                    " · " +
                    (s.history.find((a) => a.session_id === x.id)?.state ||
                      "Unmarked"),
                )
                .join(", ")}
            />
          ))}
        </Box>
      </>
    ),
    "My attendance": (
      <Box name={"Teaching attendance · " + att.attended + "/" + att.total}>
        {d.attendance.records.map((x) => (
          <Row
            key={x.id}
            title={x.subject + " · " + x.state}
            detail={pretty(x.start)}
          />
        ))}
      </Box>
    ),
    Assignments: (
      <>
        {pick}
        <div className="split">
          <div>
            <Box name="Create assignment">
              <Form submit={submit("assign")} label="Assign to class">
                {course}
                <Input name="title" label="Title" />
                <label>
                  Instructions
                  <textarea name="body" required />
                </label>
                <Input
                  name="marks"
                  type="number"
                  min="1"
                  label="Maximum marks"
                />
                <Input
                  name="due"
                  type="datetime-local"
                  label="Due (Nepal time)"
                />
                <File />
              </Form>
            </Box>
            <Box name="Assigned work">
              {d.assignments
                .filter((x) => x.course === g.id)
                .map((x) => (
                  <Row key={x.id} title={x.title} detail={pretty(x.due)}>
                    <details>
                      <summary>Extend</summary>
                      <Form submit={submit("extend")}>
                        {course}
                        <input type="hidden" name="id" value={x.id} />
                        <Input
                          name="due"
                          type="datetime-local"
                          label="New deadline"
                        />
                      </Form>
                    </details>
                  </Row>
                ))}
            </Box>
          </div>
          <Box name="Submissions">
            {reviews.map((x) => (
              <div key={x.id}>
                <Row
                  title={x.student + " · " + x.work}
                  detail={x.state + " · " + pretty(x.created)}
                />
                <p>{x.answer}</p>
                <Attachment href={x.file} />
                {x.state === "Submitted" ? (
                  <Form submit={submit("review")} label="Grade">
                    <input type="hidden" name="id" value={x.id} />
                    <Input name="feedback" label="Feedback" />
                    <Input
                      name="score"
                      required={false}
                      label={"Marks out of " + x.marks}
                      min={0}
                      max={x.marks}
                      type="number"
                    />
                    <button name="return" className="link">
                      Return for correction
                    </button>
                  </Form>
                ) : (
                  <p>
                    {x.score} {x.feedback}
                  </p>
                )}
              </div>
            ))}
          </Box>
        </div>
      </>
    ),
    "Study materials": (
      <>
        {pick}
        <Box name="Share study materials">
          <Form submit={submit("resource")} label="Share">
            {course}
            <Input name="title" label="Title" />
            <Input name="url" type="url" label="HTTPS link" required={false} />
            <File />
          </Form>
        </Box>
        <Box name="Published resources">
          {d.materials.filter((x) => x.course === g.id).map(material)}
        </Box>
      </>
    ),
    "Exam marks": (
      <>
        {pick}
        <Box name="Submit marks for verification">
          <Form submit={submit("marks")} label="Submit for verification">
            {course}
            {roster}
            <Input label="Exam name" name="exam" />
            {["internal", "external", "practical"].map((k) => (
              <Input
                key={k}
                name={k}
                type="number"
                min="0"
                max="100"
                label={k}
              />
            ))}
          </Form>
        </Box>
        {reports}
      </>
    ),
    "Coordinator tasks": duty,
    Reports: (
      <>
        {pick}
        {reports}
      </>
    ),
  };
}
