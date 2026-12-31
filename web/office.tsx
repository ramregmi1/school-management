import React from "react";
import { request, Form, Input, Box, Row, pretty } from "./shared";
export function Office({ o, load, exit }) {
  const [message, say] = React.useState("");
  const send = (action) => async (f) => {
    f.set("action", action);
    try {
      await request("office", f);
      await load();
      say("Saved");
    } catch (e) {
      say(e.message);
      return false;
    }
  };
  const pick = (name, label, list) => (
    <label>
      {label}
      <select name={name} required>
        {list.map(([id, title]) => (
          <option key={id} value={id}>
            {title}
          </option>
        ))}
      </select>
    </label>
  );
  const menu = (name, list) =>
    pick(
      name,
      name,
      list.map((x) => [x, x]),
    );
  return (
    <section>
      <div className="heading">
        <h1>
          {o.role} · {o.campus}
        </h1>
        <button onClick={exit}>Sign out</button>
      </div>
      <p role="status">{message}</p>
      {o.institutions ? (
        <Box name="Institutions" link={<a href="/admin/">Administration</a>}>
          <Form submit={send("register")}>
            <Input name="name" label="Institution" />
            <Input name="university" label="University" required={false} />
          </Form>
          {o.institutions.join(", ")}
        </Box>
      ) : (
        <Box name="Notice">
          <Form submit={send("notice")} label="Send">
            {menu("to", ["All", "Student", "Teacher"])}
            <Input name="message" label="Message" />
          </Form>
        </Box>
      )}
      {o.step && (
        <Box name="Result review">
          {o.results.map((x) => (
            <Row key={x.id} title={x.label}>
              <Form submit={send("advance")} label={"Mark " + o.step}>
                <input type="hidden" name="id" value={x.id} />
              </Form>
            </Row>
          ))}
        </Box>
      )}
      {o.programs && (
        <Box name="Programs">
          <Form submit={send("program")}>
            <Input name="department" label="Department" />
            <Input name="name" label="Name" />
            <Input type="number" name="levels" label="Levels" />
            {menu("kind", ["Semester", "Year", "Grade"])}
          </Form>
          {o.programs.map(([id, name, active]) => (
            <Row key={id} title={name}>
              <Form
                label={active ? "Archive" : "Restore"}
                submit={send("archive")}
              >
                <input type="hidden" name="id" value={id} />
              </Form>
            </Row>
          ))}
        </Box>
      )}
      {o.people && (
        <>
          <Box name="Assign work">
            <Form submit={send("assign")}>
              {pick("to", "Recipient", o.people)}
              <Input name="message" label="Task" />
            </Form>
            {o.duties.map((x, i) => (
              <p key={i}>{x}</p>
            ))}
          </Box>
          <Box name="Class routine">
            <Form submit={send("schedule")}>
              {pick("id", "Create or change", [
                ["0", "New class"],
                ...o.sessions,
              ])}
              {pick("course", "Course for new classes", o.courses)}
              <Input name="start" label="Start" type="datetime-local" />
              <Input name="end" label="End" type="datetime-local" />
              <Input name="room" label="Room" />
            </Form>
            <Form submit={send("cancel")} label="Cancel session">
              {pick("id", "Session", o.sessions)}
            </Form>
          </Box>
          <Box name="Attendance">
            <Form submit={send("staff")} label="Record teacher attendance">
              {pick("id", "Session", o.sessions)}
              {menu("state", ["Present", "Absent", "Late", "Leave"])}
            </Form>
            {o.attendance.map((x, i) => (
              <p key={i}>{x}</p>
            ))}
          </Box>
        </>
      )}
      {o.coordinators && (
        <Box name="Coordinators">{o.coordinators.join(", ")}</Box>
      )}
      {o.tickets && (
        <Box name="Requests">
          {o.tickets.map((x) => (
            <Row
              key={x.id}
              title={x.kind + " " + (x.start || "") + " " + (x.end || "")}
              detail={x.message}
            >
              <Form submit={send("respond")}>
                <input type="hidden" name="id" value={x.id} />
                {menu("status", ["Approved", "Declined", "Resolved"])}
                <Input name="response" label="Response" />
              </Form>
            </Row>
          ))}
        </Box>
      )}
      {o.activity && (
        <Box name="Activity">
          {o.activity.map((x, i) => (
            <Row
              key={i}
              title={x.action}
              detail={(x.person__campus__name || "") + " " + pretty(x.created)}
            />
          ))}
        </Box>
      )}
    </section>
  );
}
