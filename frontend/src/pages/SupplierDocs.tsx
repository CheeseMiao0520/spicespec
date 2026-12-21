import { useState } from "react";
import { PenLine } from "lucide-react";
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
  useData,
} from "../components/ui";
export default function SupplierDocs({ id, filter, revision, act, busy }: Ctx) {
  const docs = useData<Row[]>("/supplier-documents", revision);
  const [q, set] = useState(""),
    [status, pick] = useState(filter),
    [selected, show] = useState(Number(id));
  if (!docs) return <p>Loading documents…</p>;
  const rows = docs.filter(
    (d) =>
      (!status || d.status === status) &&
      [
        d.supplier,
        d.doc_number,
        d.doc_type,
        ...d.products.map((x: Row) => x.sku),
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  const d = docs.find((x) => x.id === selected);
  const close = () => {
    show(0);
    if (id) location.hash = "documents";
  };
  return (
    <>
      <Heading
        label="Supplier documents"
        sub="Review expiry dates, record completeness and affected products."
      />
      <section className="panel">
        <FilterBar
          value={q}
          set={set}
          placeholder="Search supplier, document or SKU"
        >
          <Select
            label="All statuses"
            value={status}
            set={pick}
            items={["EXPIRED", "EXPIRING", "INCOMPLETE", "MISSING", "VALID"]}
          />
        </FilterBar>
        <DataTable
          key={status + q}
          rows={rows}
          clear={() => {
            set("");
            pick("");
          }}
          heads={[
            "Supplier",
            "Document",
            "Expires",
            "Status",
            "Linked SKUs",
            "",
          ]}
          render={(r) => (
            <tr key={r.id} onClick={() => show(r.id)}>
              <td>
                <b>{r.supplier}</b>
              </td>
              <td>
                {r.doc_number || "No document"}
                <small>{r.doc_type.replace("_", " ")}</small>
              </td>
              <td>{day(r.expiry_date)}</td>
              <td>
                <StatusPill s={r.status} />
              </td>
              <td>
                {r.products.length}
                {r.affected.length > 0 && (
                  <small className="dangerText">
                    {r.affected.length} affected
                  </small>
                )}
              </td>
              <td>
                <button
                  className="plain"
                  aria-label={"Edit document " + r.id}
                  onClick={() => show(r.id)}
                >
                  <PenLine size={16} />
                </button>
              </td>
            </tr>
          )}
        />
      </section>
      {d && (
        <Modal
          name={d.supplier + " · " + d.doc_type.replace("_", " ")}
          close={close}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = Object.fromEntries(new FormData(e.currentTarget));
              act(
                "/supplier-documents/" + d.id,
                {
                  doc_number: f.doc_number || null,
                  issue_date: f.issue_date || null,
                  expiry_date: f.expiry_date || null,
                  missing_fields_json: String(f.missing)
                    .split(",")
                    .map((x) => x.trim())
                    .filter(Boolean),
                },
                "PATCH",
                "Document updated",
                close,
              );
            }}
          >
            <label>
              Document number
              <input name="doc_number" defaultValue={d.doc_number} />
            </label>
            <div className="pair">
              <label>
                Issue date
                <input
                  type="date"
                  name="issue_date"
                  defaultValue={d.issue_date}
                />
              </label>
              <label>
                Expiry date
                <input
                  type="date"
                  name="expiry_date"
                  defaultValue={d.expiry_date}
                />
              </label>
            </div>
            <label>
              Missing fields · comma separated
              <input
                name="missing"
                defaultValue={d.missing_fields_json.join(", ")}
              />
            </label>
            <b>Linked products · {d.affected.length} affected</b>
            <div className="tags">
              {d.products.map((i: Row) => (
                <a
                  className="button"
                  key={i.id}
                  href={"#products/" + i.id + "/2"}
                >
                  {i.sku}
                </a>
              ))}
              {!d.products.length && "No matching requirements"}
            </div>
            <p>
              A valid replacement from the same supplier covers earlier records
              of this type.
            </p>
            <button className="primary" disabled={busy}>
              Update document
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
