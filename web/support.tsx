import React, { useEffect, useState } from "react";
import { ChevronDown, RefreshCw } from "lucide-react";
import { Box, Form, Input, pretty, request } from "./shared";
import "./support.css";

export type Case = {
  id: number;
  subject: string;
  category: string;
  status: "Open" | "Working" | "Resolved";
  updated: string;
  created: string;
  revision: number;
  priority: string;
  requester?: string;
  number?: string;
  role?: string;
  mine?: boolean;
  assigned?: string;
  thread: { staff: boolean; text: string; at: string }[];
};

export function Ticket({
  item,
  staff = false,
  submit,
  expanded = false,
}: {
  item: Case;
  staff?: boolean;
  submit: (form: FormData) => Promise<boolean>;
  expanded?: boolean;
}) {
  const resolved = item.status === "Resolved";
  const send = (action: string) => async (f: FormData) => {
    f.set("id", String(item.id));
    f.set("revision", String(item.revision));
    f.set("action", action);
    return submit(f);
  };
  const priority = (
    <label>
      Priority
      <select name="priority" defaultValue={item.priority}>
        {["Normal", "High", "Urgent"].map((p) => (
          <option key={p}>{p}</option>
        ))}
      </select>
    </label>
  );
  return (
    <details className="support-case" open={expanded || undefined}>
      <summary>
        <span className="case-name">
          <b>
            #{item.id} · {item.subject}
          </b>
          <small>
            {staff && item.requester + " · " + item.number + " · "}
            {item.category} · {pretty(item.updated)}
          </small>
        </span>
        <span
          className={
            "tag " +
            (resolved ? "Ongoing" : item.status === "Open" ? "" : "Completed")
          }
        >
          {item.status === "Working" ? "In progress" : item.status}
        </span>
        <ChevronDown size={16} />
      </summary>
      <div className="case-meta">
        <span
          className={
            "tag " + (item.priority === "Urgent" ? "Cancelled" : "Completed")
          }
        >
          {item.priority} priority
        </span>
        {staff && (
          <small>
            {item.role} ·{" "}
            {item.mine
              ? "Assigned to you"
              : item.assigned
                ? "Assigned to " + item.assigned
                : "Unassigned"}
          </small>
        )}
      </div>
      {item.thread.map((msg, i) => (
        <div className={"case-note " + (msg.staff ? "agent" : "")} key={i}>
          <small>
            <b>{msg.staff ? "IT support" : staff ? item.requester : "You"}</b> ·{" "}
            {pretty(msg.at)}
          </small>
          <p>{msg.text}</p>
        </div>
      ))}
      <div key={item.revision}>
        {staff && !resolved && (
          <>
            <Form
              label={item.mine ? "Update priority" : "Assign to me"}
              submit={send("claim")}
            >
              {priority}
            </Form>
            <Form
              label="Send reply"
              submit={async (f) => {
                const close = f.has("close");
                f.delete("close");
                return send(close ? "resolve" : "reply")(f);
              }}
            >
              <input name="priority" type="hidden" value={item.priority} />
              <label>
                Reply
                <textarea required name="message" maxLength={3000} />
              </label>
              <label>
                <input type="checkbox" name="close" />
                Mark resolved with this reply
              </label>
              <small>Replying assigns the ticket to you.</small>
            </Form>
          </>
        )}
        {!staff && (
          <Form
            label={resolved ? "Reopen ticket" : "Add message"}
            submit={send(resolved ? "reopen" : "follow_up")}
          >
            <label>
              {resolved ? "What still needs attention?" : "Follow-up message"}
              <textarea required name="message" maxLength={3000} />
            </label>
          </Form>
        )}
      </div>
    </details>
  );
}

export function Support() {
  const [cases, setCases] = useState<Case[]>();
  const [message, say] = useState("");
  const [error, fail] = useState("");
  async function load() {
    try {
      const data = await request("support");
      setCases(data.cases);
      fail("");
    } catch (e) {
      fail(e.message);
    }
  }
  useEffect(() => {
    load();
    const timer = setInterval(load, 30000);
    return () => clearInterval(timer);
  }, []);
  async function submit(f: FormData) {
    try {
      const data = await request("support", f);
      say("Ticket #" + data.id + " saved.");
      await load();
      return true;
    } catch (e) {
      say("");
      fail(e.message);
      return false;
    }
  }
  return (
    <div className="case-page">
      <div role="status">{message}</div>
      {error && <p role="alert">{error}</p>}
      <div className="split">
        <Box
          name="My support tickets"
          link={
            <button className="link" onClick={load}>
              <RefreshCw size={15} />
              Refresh
            </button>
          }
        >
          {cases?.length ? (
            cases.map((item) => (
              <Ticket key={item.id} item={item} submit={submit} />
            ))
          ) : (
            <small>
              {cases
                ? "No tickets yet. Open a ticket to contact your campus IT team."
                : "Loading tickets…"}
            </small>
          )}
        </Box>
        <Box name="New support ticket">
          <small>
            Only you and your campus IT team can view this conversation. Leave
            out passwords, reset links and academic records.
          </small>
          <Form
            label="Open ticket"
            submit={(f) => {
              f.set("action", "open");
              return submit(f);
            }}
          >
            <label>
              Category
              <select name="category" defaultValue="Portal">
                {["Account", "Portal", "Network", "Device", "Other"].map(
                  (c) => (
                    <option key={c}>{c}</option>
                  ),
                )}
              </select>
            </label>
            <Input label="Subject" name="subject" maxLength={150} />
            <label>
              Describe the issue
              <textarea name="message" required rows={5} maxLength={3000} />
            </label>
          </Form>
        </Box>
      </div>
    </div>
  );
}
