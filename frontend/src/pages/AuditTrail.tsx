import { useState } from "react";
import { ChevronRight } from "lucide-react";
import {
  Ctx,
  Row,
  Heading,
  Select,
  DataTable,
  FilterBar,
  Modal,
  time,
  title,
  useData,
  Timeline,
} from "../components/ui";
export default function AuditTrail({ id, filter, revision }: Ctx) {
  const list = useData<Row[]>(
    "/audit-log" +
      (filter ? "?entity_type=specification&entity_id=" + filter : ""),
    revision,
  );
  const [q, set] = useState(""),
    [type, pick] = useState(""),
    [selected, show] = useState(Number(id));
  if (!list) return <p>Loading activity…</p>;
  const rows = list.filter(
    (a) =>
      (!type || a.entity_type === type) &&
      [
        a.changed_by,
        a.action,
        a.after_json?.sku,
        a.after_json?.doc_number,
        a.after_json?.supplier,
        a.entity_id,
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  const a = list.find((x) => x.id === selected);
  return (
    <>
      <Heading
        label="Audit trail"
        sub={
          list.length +
          " events · " +
          (filter ? "Specification #" + filter : "All records") +
          " · Append-only history"
        }
      >
        {filter && <a href="#audit">All events</a>}
      </Heading>
      <section className="panel">
        <FilterBar
          value={q}
          set={set}
          placeholder="Search SKU, actor, action or ID"
        >
          <Select
            label="All entities"
            items={["specification", "document", "approval"]}
            value={type}
            set={pick}
          />
        </FilterBar>
        <DataTable
          key={q + type}
          clear={() => {
            set("");
            pick("");
          }}
          rows={rows}
          heads={[
            "When",
            "Record",
            "Action",
            "Changed by",
            "Reason or reference",
            "",
          ]}
          render={(r) => (
            <tr key={r.id} onClick={() => show(r.id)}>
              <td>{time(r.changed_at)}</td>
              <td>
                <b>
                  {r.after_json?.sku ||
                    r.after_json?.supplier ||
                    r.after_json?.doc_number ||
                    "Document"}
                </b>{" "}
                {r.after_json?.version && "v" + r.after_json.version}
                <small>
                  {title(r.entity_type)} #{r.entity_id}
                </small>
              </td>
              <td>{title(r.action)}</td>
              <td>{r.changed_by}</td>
              <td>
                {r.after_json?.reason ||
                  r.after_json?.number ||
                  r.after_json?.status ||
                  "—"}
              </td>
              <td>
                <button
                  aria-label={"Inspect event " + r.id}
                  className="plain"
                  onClick={() => show(r.id)}
                >
                  <ChevronRight size={17} />
                </button>
              </td>
            </tr>
          )}
        />
      </section>
      {a && (
        <Modal
          name={"Event #" + a.id + " · " + title(a.action)}
          close={() => {
            show(0);
            if (id) location.hash = "audit";
          }}
        >
          <div className="pad">
            <p>
              {a.changed_by} · {new Date(a.changed_at).toUTCString()}
            </p>
            <h3>
              {a.after_json?.sku}{" "}
              {a.after_json?.reason || a.after_json?.doc_number}
            </h3>
            <div className="pair">
              {["before", "after"].map((k) => (
                <div key={k}>
                  <b>{title(k)}</b>
                  <pre>{JSON.stringify(a[k + "_json"], null, 2)}</pre>
                </div>
              ))}
            </div>
            <h3>Related events</h3>
            <Timeline
              rows={list
                .filter(
                  (r) =>
                    r.entity_type === a.entity_type &&
                    r.entity_id === a.entity_id,
                )
                .slice(0, 5)}
            />
          </div>
        </Modal>
      )}
    </>
  );
}
