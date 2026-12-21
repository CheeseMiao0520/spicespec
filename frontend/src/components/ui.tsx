import { useState, useEffect, ReactNode } from "react";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  X,
  Check,
  AlertTriangle,
  CircleAlert,
} from "lucide-react";
import garlic from "../assets/roles/garlic.svg";
import bbq from "../assets/roles/bbq.svg";
import lemon from "../assets/roles/lemon.svg";
import honey from "../assets/roles/honey.svg";
export const friends = { garlic, bbq, lemon, honey };
export type Row = Record<string, any>;
export type Ctx = {
  summary: Row;
  id: string;
  filter: string;
  revision: number;
  act: (
    url: string,
    body?: any,
    method?: string,
    msg?: string,
    done?: (data: any) => void,
  ) => Promise<void>;
  busy: boolean;
};
export const title = (s: string) =>
  s
    ?.toLowerCase()
    .replaceAll("_", " ")
    .replace(/^\w/, (c) => c.toUpperCase());
export function fmt(v: any): string {
  if (v == null || v === "") return "—";
  if (Array.isArray(v)) return v.join(", ") || "None";
  if (typeof v === "object")
    return Object.entries(v)
      .map(([k, x]) => title(k) + " · " + fmt(x))
      .join(" / ");
  return String(v);
}
export const day = (v: string) =>
  v
    ? new Date(v.slice(0, 10) + "T12:00:00").toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "—";
export const time = (v: string) =>
  new Date(v).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
export async function api(url: string, method = "GET", body?: unknown) {
  const r = await fetch("/api" + url, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-Actor": localStorage.actor || "Maya Chen",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : d.detail?.[0]?.msg || "Could not save this change.",
    );
  return d;
}
export function useData<T>(url: string, revision: number) {
  const [state, set] = useState<{ url: string; data?: T; error?: string }>({
    url: "",
  });
  useEffect(() => {
    let active = true;
    if (url)
      api(url)
        .then((data) => active && set({ url, data }))
        .catch((e) => active && set({ url, error: e.message }));
    return () => {
      active = false;
    };
  }, [url, revision]);
  if (url && state.url === url && state.error) throw Error(state.error);
  return state.url === url ? state.data : undefined;
}
export function StatusPill({ s }: { s: string }) {
  const bad = [
    "EXPIRED",
    "MISSING",
    "INCOMPLETE",
    "VALIDATION_FAILED",
    "REJECTED",
    "ACTIVATION_BLOCKED",
    "blocking",
  ].includes(s);
  const warn = [
    "EXPIRING",
    "IN_REVIEW",
    "review",
    "CHANGES_REQUESTED",
  ].includes(s);
  const pass = ["ACTIVE", "VALID", "unchanged", "APPROVE"].includes(s);
  const Icon = bad ? CircleAlert : warn ? AlertTriangle : pass ? Check : null;
  return (
    <span
      className={
        "pill " +
        (bad
          ? "red"
          : warn
            ? "yellow"
            : pass
              ? "green"
              : s === "APPROVED_SCHEDULED" || s === "changed"
                ? "blue"
                : "gray")
      }
    >
      {Icon && <Icon size={13} strokeWidth={2.4} />}
      {s === "APPROVED_SCHEDULED"
        ? "Scheduled"
        : s === "EXPIRING"
          ? "Expiring soon"
          : title(s)}
    </span>
  );
}
export function RoleBanner({
  role,
  children,
  kind = "",
}: {
  role: keyof typeof friends;
  children: ReactNode;
  kind?: string;
}) {
  return (
    <section className={"banner " + kind}>
      <img src={friends[role]} alt="" />
      <div>{children}</div>
    </section>
  );
}
export function StatCard({ icon: Icon, label, n, to, tone }: Row) {
  return (
    <a className="stat panel" href={to}>
      <div className={"icon " + tone}>
        <Icon size={21} />
      </div>
      <div>
        <span>{label}</span>
        <b>{n}</b>
      </div>
      <ArrowUpRight size={17} />
    </a>
  );
}
export function EmptyState({ clear }: { clear?: () => void }) {
  return (
    <div className="empty">
      <img src={honey} alt="" />
      <b>No matching records</b>
      {clear ? (
        <button onClick={clear}>Clear filters</button>
      ) : (
        <a href="#dashboard">Back to dashboard</a>
      )}
    </div>
  );
}
export function FilterBar({
  value,
  set,
  children,
  placeholder = "Search records",
}: Row) {
  return (
    <div className="filters">
      <label className="search">
        <Search size={17} />
        <input
          placeholder={placeholder}
          aria-label={placeholder}
          value={value}
          onChange={(e) => set(e.target.value)}
        />
        {value && (
          <button
            className="plain"
            onClick={() => set("")}
            aria-label="Clear search"
          >
            <X size={16} />
          </button>
        )}
      </label>
      {children}
    </div>
  );
}
export function Select({ items, value, set, label }: Row) {
  return (
    <select
      value={value}
      aria-label={label}
      onChange={(e) => set(e.target.value)}
    >
      <option value="">{label}</option>
      {items.map((x: string) => (
        <option key={x} value={x}>
          {x.includes("-") || x === "BBQ" || x.includes(" ") ? x : title(x)}
        </option>
      ))}
    </select>
  );
}
export function DataTable({
  heads,
  rows,
  render,
  limit = 10,
  clear,
}: {
  heads: string[];
  rows: Row[];
  render: (r: Row) => ReactNode;
  limit?: number;
  clear?: () => void;
}) {
  const [page, go] = useState(0);
  const count = Math.ceil(rows.length / limit),
    current = Math.max(0, Math.min(page, count - 1));
  if (!rows.length) return <EmptyState clear={clear} />;
  return (
    <>
      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              {heads.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(current * limit, (current + 1) * limit).map(render)}
          </tbody>
        </table>
      </div>
      {count > 1 && (
        <div className="pager">
          <span>
            {current * limit + 1}–{Math.min((current + 1) * limit, rows.length)}{" "}
            of {rows.length}
          </span>
          <button
            aria-label="Previous"
            disabled={!current}
            onClick={() => go(current - 1)}
          >
            <ChevronLeft size={16} />
          </button>
          {current + 1} / {count}
          <button
            aria-label="Next"
            disabled={current + 1 === count}
            onClick={() => go(current + 1)}
          >
            <ChevronRight size={16} />
          </button>
        </div>
      )}
    </>
  );
}
export function Modal({ name, close, children }: Row) {
  useEffect(() => {
    function esc(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [close]);
  return (
    <div
      className="shade"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section
        className="panel modal"
        role="dialog"
        aria-modal="true"
        aria-label={name}
      >
        <header>
          <h2>{name}</h2>
          <button onClick={close} aria-label="Close" className="plain">
            <X />
          </button>
        </header>
        {children}
      </section>
    </div>
  );
}
export function Timeline({ rows }: { rows: Row[] }) {
  return (
    <div className="timeline">
      {rows.map((a) => (
        <a href={"#audit/" + a.id} key={a.id}>
          <i />
          <div>
            <b>
              {a.after_json?.sku ||
                a.after_json?.supplier ||
                "Document #" + a.entity_id}{" "}
              · {title(a.action)}
            </b>
            <small>
              {a.changed_by} · {time(a.changed_at)}
            </small>
          </div>
          <ChevronRight size={15} />
        </a>
      ))}
    </div>
  );
}
export function Heading({ label, sub, children }: Row) {
  return (
    <div className="heading">
      <div>
        <h1>{label}</h1>
        <p>{sub}</p>
      </div>
      {children}
    </div>
  );
}
