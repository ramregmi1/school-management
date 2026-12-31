import React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
const button = cva(
  "btn inline-flex items-center justify-center gap-2 rounded-lg font-semibold disabled:opacity-50",
);
export function Button({ asChild = false, ...props }: any) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={button()} {...props} />;
}
export async function request(url: string, form?: FormData) {
  const token =
    document.cookie
      .split("; ")
      .find((x) => x.startsWith("csrftoken="))
      ?.slice(10) || "";
  const r = await fetch(
    "/api/" + url + "/",
    form
      ? { method: "POST", headers: { "X-CSRFToken": token }, body: form }
      : {},
  );
  const o = await r.json().catch(() => ({}));
  if (!r.ok)
    throw Error(
      o.error || "Unable to process this request. Check access and try again.",
    );
  return o;
}
export function Form({
  submit,
  children,
  label = "Save",
  after = () => {},
}: any) {
  const [busy, set] = React.useState(false);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        let f = e.currentTarget;
        let info = new FormData(f);
        let action = (e.nativeEvent as SubmitEvent)
          .submitter as HTMLButtonElement;
        if (action?.name) info.set(action.name, "1");
        set(true);
        try {
          if ((await submit(info)) !== false) {
            f.reset();
            after();
          }
        } finally {
          set(false);
        }
      }}
    >
      {children}
      <Button disabled={busy}>{busy ? "Saving…" : label}</Button>
    </form>
  );
}
export function Input({ label, name, type = "text", ...props }: any) {
  return (
    <label>
      {label}
      <input required type={type} name={name} {...props} />
    </label>
  );
}
export function File() {
  return (
    <Input
      label="Attachment · PDF, TXT, JPG or PNG up to 5 MB"
      type="file"
      name="file"
      required={false}
    />
  );
}
export function Box({ name, children, link }: any) {
  return (
    <article>
      <div className="flex justify-between gap-2 items-center mb-3">
        <h2>{name}</h2>
        {link}
      </div>
      {React.Children.count(children) ? (
        children
      ) : (
        <small>No records yet</small>
      )}
    </article>
  );
}
export function Row({ title, detail, children }: any) {
  return (
    <div className="row">
      <div className="flex-1 min-w-32">
        <b>{title}</b>
        <small>{detail}</small>
      </div>
      {children}
    </div>
  );
}
export function Attachment({ href }: any) {
  return href ? <a href={href}>Download file</a> : null;
}
export function at(t) {
  return new Date(t).toLocaleTimeString("en-GB", {
    timeZone: "Asia/Kathmandu",
    hour: "2-digit",
    minute: "2-digit",
  });
}
export function day(t) {
  return new Date(t).toLocaleDateString("sv-SE", {
    timeZone: "Asia/Kathmandu",
  });
}
export function pretty(t) {
  return (
    new Date(t).toLocaleDateString("en-GB", {
      timeZone: "Asia/Kathmandu",
      day: "numeric",
      month: "short",
      weekday: "short",
    }) +
    " · " +
    at(t)
  );
}
