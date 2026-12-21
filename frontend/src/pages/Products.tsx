import { useState } from "react";
import { ArrowLeft, ChevronRight, Copy } from "lucide-react";
import {
  Ctx,
  Row,
  Heading,
  Select,
  StatusPill,
  DataTable,
  FilterBar,
  Modal,
  day,
  fmt,
  title,
  useData,
} from "../components/ui";
const cats = [
  "Garlic Butter",
  "BBQ",
  "Honey Mustard",
  "Teriyaki",
  "Lemon Pepper",
];
export default function Products(ctx: Ctx) {
  const { id, summary, revision } = ctx;
  const [q, set] = useState(""),
    [cat, category] = useState(""),
    [site, where] = useState("");
  const rows = useData<Row[]>(id ? "" : "/products", revision);
  if (id) return <Detail {...ctx} />;
  if (!rows) return <p>Loading products…</p>;
  const filtered = rows.filter(
    (r) =>
      (!cat || cat === r.category) &&
      (!site || r.sites.includes(site)) &&
      (r.sku + " " + r.name).toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <>
      <Heading
        label="Products & specs"
        sub={
          rows.length +
          " products across " +
          summary.sites.length +
          " manufacturing sites"
        }
      />
      <section className="panel">
        <FilterBar value={q} set={set} placeholder="Search by SKU or product">
          <Select
            value={cat}
            set={category}
            label="All categories"
            items={cats}
          />
          <Select
            value={site}
            set={where}
            label="All sites"
            items={summary.sites}
          />
        </FilterBar>
        <DataTable
          key={q + site + cat}
          clear={() => {
            set("");
            category("");
            where("");
          }}
          heads={["Product", "SKU", "Site", "Version", "Status", ""]}
          rows={filtered}
          render={(r) => (
            <tr key={r.id} onClick={() => (location.hash = "products/" + r.id)}>
              <td>
                <a className="item" href={"#products/" + r.id}>
                  <i
                    style={{
                      background: [
                        "#e9b764",
                        "#be533e",
                        "#e5963f",
                        "#986341",
                        "#9baa5d",
                      ][cats.indexOf(r.category)],
                    }}
                  />
                  {r.name}
                </a>
              </td>
              <td>{r.sku}</td>
              <td>{fmt(r.sites)}</td>
              <td>v{r.version}</td>
              <td>
                <StatusPill s={r.status} />
              </td>
              <td>
                <ChevronRight size={16} />
              </td>
            </tr>
          )}
        />
      </section>
    </>
  );
}
function Detail({ id, summary, revision, act, busy, filter }: Ctx) {
  const p = useData<Row>("/products/" + id, revision),
    docs = useData<Row[]>("/supplier-documents", revision);
  const [tab, pick] = useState(Number(filter) || 0),
    [open, show] = useState(false);
  if (!p) return <p>Loading…</p>;
  const v = p.versions.find((s: Row) => s.status === "ACTIVE"),
    items =
      docs?.filter((d) => d.products.some((i: Row) => i.id === p.id)) || [];
  return (
    <>
      <a className="back" href="#products">
        <ArrowLeft size={16} /> Products & specs
      </a>
      <Heading
        label={p.name}
        sub={p.sku + "   /   " + p.brand + "   /   Active v" + v.version}
      >
        <button className="primary" onClick={() => show(true)}>
          <Copy size={16} />
          Clone active spec
        </button>
      </Heading>
      <section className="panel">
        <div className="tabs">
          {["Overview", "Specifications", "Documents", "Version history"].map(
            (x, i) => (
              <button
                key={x}
                className={i === tab ? "on" : ""}
                onClick={() => pick(i)}
              >
                {x}
              </button>
            ),
          )}
        </div>
        {tab === 0 && (
          <div className="pad">
            <h2>Product master</h2>
            <dl>
              {Object.entries({
                category: p.category,
                packaging: p.packaging_spec_json,
                sites: v.values.sites,
                effective_date: day(v.effective_date),
                approved_by: v.approved_by,
                revision_count: p.versions.length,
              }).map(([k, val]) => (
                <div key={k}>
                  <dt>{title(k)}</dt>
                  <dd>{fmt(val)}</dd>
                </div>
              ))}
            </dl>
            <h2>Supply partners</h2>
            {p.links.map((l: Row) => (
              <div className="line" key={l.id}>
                <b>{l.supplier}</b>
                {l.material_name} · {l.type}
                <span>{fmt(l.required_doc_types_json)}</span>
              </div>
            ))}
          </div>
        )}
        {tab === 1 && (
          <div className="pad">
            <h2>Active specification · v{v.version}</h2>
            <dl>
              {Object.entries(v.values).map(([k, val]) => (
                <div key={k}>
                  <dt>{title(k)}</dt>
                  <dd>{fmt(val)}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
        {tab === 2 && (
          <DataTable
            rows={items}
            heads={["Supplier", "Document", "Expires", "Status"]}
            render={(d) => (
              <tr key={d.id}>
                <td>
                  <a href={"#documents/" + d.id}>{d.supplier}</a>
                </td>
                <td>{d.doc_number || d.doc_type}</td>
                <td>{day(d.expiry_date)}</td>
                <td>
                  <StatusPill s={d.status} />
                </td>
              </tr>
            )}
          />
        )}
        {tab === 3 && (
          <DataTable
            heads={[
              "Version",
              "Status",
              "Effective date",
              "Approved by",
              "Replaced by",
              "",
            ]}
            rows={p.versions}
            render={(r) => (
              <tr key={r.id}>
                <td>
                  <b>v{r.version}</b>
                </td>
                <td>
                  <StatusPill s={r.status} />
                </td>
                <td>{day(r.effective_date)}</td>
                <td>{r.approved_by || "—"}</td>
                <td>
                  {p.versions.find((x: Row) => x.id === r.superseded_by_id)
                    ?.version || "—"}
                </td>
                <td>
                  <a href={"#changes/" + r.id}>Compare</a>
                </td>
              </tr>
            )}
          />
        )}
      </section>
      {open && (
        <Modal name="Clone active specification" close={() => show(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              act(
                "/products/" + id + "/specifications",
                { ...data, from_spec_id: v.id },
                "POST",
                "Draft created",
                (d) => (location.hash = "changes/" + d.id),
              );
            }}
          >
            <p>
              {p.sku} · Starting from v{v.version}
            </p>
            <label>
              New version
              <input
                name="version"
                required
                pattern="[1-9][0-9]*[.][0-9]+"
                defaultValue={
                  Math.max(...p.versions.map((x: Row) => parseInt(x.version))) +
                  1 +
                  ".0"
                }
              />
            </label>
            <label>
              Effective date (UTC)
              <input
                type="date"
                name="effective_date"
                defaultValue={summary.today}
                required
              />
            </label>
            <label>
              Reason for change
              <textarea
                required
                name="reason"
                placeholder="What needs to change?"
              />
            </label>
            <button disabled={busy} className="primary">
              Create draft
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
