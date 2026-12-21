import {
  Boxes,
  ClipboardCheck,
  ShieldAlert,
  FileClock,
  ArrowRight,
  ChevronRight,
} from "lucide-react";
import {
  Ctx,
  Row,
  RoleBanner,
  StatCard,
  StatusPill,
  Timeline,
  title,
} from "../components/ui";
const colors = [
  "#659877",
  "#e3c6a4",
  "#f1b546",
  "#7397ae",
  "#dc644b",
  "#a998b1",
  "#c8bab3",
  "#a9382d",
  "#d4a33c",
  "#cf7153",
];
export default function Dashboard({ summary: s }: Ctx) {
  const entries = Object.entries(s.specs).sort(
    (a, b) => Number(b[1]) - Number(a[1]),
  ) as [string, number][];
  const total = entries.reduce((n, x) => n + x[1], 0);
  let stop = 0;
  const gradient = entries
    .map(
      ([, n], i) =>
        colors[i] + " " + stop + "% " + (stop += (n * 100) / total) + "%",
    )
    .join(",");
  const docs = Object.values(s.docs) as number[],
    sum = docs.reduce((a, b) => a + b, 0);
  const todo = s.queue
    .filter((v: Row) =>
      [
        "VALIDATION_FAILED",
        "ACTIVATION_BLOCKED",
        "IN_REVIEW",
        "CHANGES_REQUESTED",
      ].includes(v.status),
    )
    .slice(0, 5);
  return (
    <>
      <RoleBanner role="garlic" kind="hero">
        <small>DAILY QUALITY BRIEF</small>
        <h1>Today’s flavor check</h1>
        <p>
          {s.pending} changes await review. {s.blocking} revisions need
          attention.
        </p>
        <a href="#changes//blocked" className="primary">
          Review blockers <ArrowRight size={16} />
        </a>
      </RoleBanner>
      <div className="stats">
        {[
          [Boxes, "Products", s.products, "#products", "green"],
          [
            ClipboardCheck,
            "Pending reviews",
            s.pending,
            "#changes//IN_REVIEW",
            "yellow",
          ],
          [
            ShieldAlert,
            "Blocked revisions",
            s.blocking,
            "#changes//blocked",
            "red",
          ],
          [
            FileClock,
            "Expired documents",
            s.expired,
            "#documents//EXPIRED",
            "peach",
          ],
        ].map(([icon, label, n, to, tone]: any) => (
          <StatCard key={label} {...{ icon, label, n, to, tone }} />
        ))}
      </div>
      <div className="split">
        <section className="panel">
          <header>
            <h2>Specification status</h2>
            <small>All versions</small>
          </header>
          <div className="chart">
            <div
              className="donut"
              style={{ background: "conic-gradient(" + gradient + ")" }}
            >
              <div>
                <b>{total}</b>
                <small>Versions</small>
              </div>
            </div>
            <div className="legend">
              {entries.map(([key, n], i) => (
                <div key={key}>
                  <i style={{ background: colors[i] }} />
                  {key === "APPROVED_SCHEDULED" ? "Scheduled" : title(key)}
                  <b>{n}</b>
                </div>
              ))}
            </div>
          </div>
        </section>
        <section className="panel">
          <header>
            <h2>Document health</h2>
            <small>{sum} records</small>
          </header>
          <div className="bars">
            {["VALID", "EXPIRING", "EXPIRED", "INCOMPLETE", "MISSING"].map(
              (k, i) => (
                <a href={"#documents//" + k} key={k}>
                  <span>
                    {
                      [
                        "Valid",
                        "Expiring soon",
                        "Expired",
                        "Incomplete",
                        "Missing",
                      ][i]
                    }
                  </span>
                  <div>
                    <i
                      style={{
                        background: [
                          "#679a79",
                          "#f0b542",
                          "#df6956",
                          "#ad8b68",
                          "#bfae9d",
                        ][i],
                        width: ((s.docs[k] || 0) * 100) / sum + "%",
                      }}
                    />
                  </div>
                  <b>{s.docs[k] || 0}</b>
                </a>
              ),
            )}
          </div>
        </section>
        <section className="panel">
          <header>
            <h2>Action required</h2>
            <a href="#changes">
              View queue <ArrowRight size={15} />
            </a>
          </header>
          {todo.length ? (
            todo.map((q: Row) => (
              <a href={"#changes/" + q.id} className="task" key={q.id}>
                <div>
                  <b>{q.name}</b>
                  <small>
                    {q.sku} · v{q.version}
                  </small>
                </div>
                <StatusPill s={q.status} />
                <ChevronRight size={16} />
              </a>
            ))
          ) : (
            <p className="pad">All caught up.</p>
          )}
        </section>
        <section className="panel">
          <header>
            <h2>Recent changes</h2>
            <a href="#audit">
              View log <ArrowRight size={15} />
            </a>
          </header>
          <Timeline rows={s.recent} />
        </section>
      </div>
    </>
  );
}
