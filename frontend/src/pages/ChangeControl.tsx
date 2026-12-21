import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ClipboardCheck,
  PenLine,
  Play,
  RefreshCw,
} from "lucide-react";
import {
  Ctx,
  Row,
  Heading,
  Select,
  StatusPill,
  DataTable,
  FilterBar,
  Modal,
  RoleBanner,
  day,
  fmt,
  title,
  useData,
} from "../components/ui";
const states = [
  "blocked",
  "IN_REVIEW",
  "VALIDATION_FAILED",
  "DRAFT",
  "CHANGES_REQUESTED",
  "APPROVED_SCHEDULED",
  "ACTIVATION_BLOCKED",
  "REJECTED",
  "ACTIVE",
  "SUPERSEDED",
];
export default function ChangeControl(ctx: Ctx) {
  const { summary: s, id, act, busy, filter } = ctx;
  const [q, set] = useState(""),
    [status, pick] = useState(filter);
  if (id) return <Diff {...ctx} />;
  const rows = s.queue.filter(
    (v: Row) =>
      (!status ||
        (status === "blocked"
          ? ["ACTIVATION_BLOCKED", "VALIDATION_FAILED"].includes(v.status)
          : status === v.status)) &&
      (v.sku + " " + v.name + " " + v.reason)
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  return (
    <>
      <Heading
        label="Change control"
        sub="Compare revisions, resolve findings and release specifications."
      >
        <button
          disabled={busy}
          onClick={() => act("/admin/run-activation-check")}
        >
          <Play size={15} />
          Run activation check
        </button>
      </Heading>
      <RoleBanner role="bbq" kind="mini">
        <h2>{s.pending} revisions ready for review</h2>
        <p>
          {s.blocking} blocked · {s.specs.APPROVED_SCHEDULED || 0} scheduled for
          release
        </p>
      </RoleBanner>
      <section className="panel">
        <FilterBar value={q} set={set} placeholder="Search changes">
          <Select
            items={states}
            value={status}
            set={pick}
            label="All statuses"
          />
        </FilterBar>
        <DataTable
          key={q + status}
          clear={() => {
            pick("");
            set("");
          }}
          rows={rows}
          heads={[
            "Product",
            "Change reason",
            "Version",
            "Effective",
            "Status",
            "",
          ]}
          render={(v) => (
            <tr key={v.id} onClick={() => (location.hash = "changes/" + v.id)}>
              <td>
                <a href={"#changes/" + v.id}>{v.sku}</a>
                <small>{v.name}</small>
              </td>
              <td>{v.reason}</td>
              <td>v{v.version}</td>
              <td>{day(v.effective_date)}</td>
              <td>
                <StatusPill s={v.status} />
              </td>
              <td>
                <ArrowRight size={16} />
              </td>
            </tr>
          )}
        />
      </section>
    </>
  );
}
const fields: Row = {
  ingredients: "Ingredients",
  allergens: "Allergens",
  sodium_mg: "Sodium / serving (mg)",
  net_weight_g: "Net weight (g)",
  label_version: "Label version",
  sites: "Manufacturing sites",
  process_params_json: "Process parameters",
  site_parameters: "Site parameters",
  effective_date: "Effective date",
};
function DiffRow({ r }: { r: Row }) {
  return (
    <tr className={r.change_type}>
      <td>
        <b>{fields[r.field] || title(r.field)}</b>
      </td>
      <td>{fmt(r.old_value)}</td>
      <td>{fmt(r.new_value)}</td>
      <td>
        <StatusPill s={r.change_type} />
        {r.rule_code && (
          <>
            <code>{r.rule_code}</code>
            <small>{r.message}</small>
          </>
        )}
      </td>
    </tr>
  );
}
function Diff(ctx: Ctx) {
  const { id, act, busy, revision, summary } = ctx;
  const d = useData<Row>("/specifications/" + id + "/diff", revision);
  const [open, show] = useState(""),
    [only, toggle] = useState(false);
  if (!d) return <p>Loading revision…</p>;
  const { product: p, spec: s, request: c, base: b, diff, issues } = d;
  const count = issues.filter((i: Row) => i.severity === "blocking").length;
  const warnings = issues.length - count;
  const editable = ["VALIDATION_FAILED", "CHANGES_REQUESTED", "DRAFT"].includes(
    s.status,
  );
  const review = s.status === "IN_REVIEW",
    scheduled = s.status === "APPROVED_SCHEDULED",
    blocked = s.status === "ACTIVATION_BLOCKED",
    final = ["SUPERSEDED", "REJECTED", "ACTIVE"].includes(s.status);
  const data = Object.fromEntries(diff.map((r: Row) => [r.field, r.new_value]));
  const csv = (v: FormDataEntryValue | null) =>
    String(v || "")
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
  const close = () => show("");
  const decision = (a: string) =>
    act(
      "/change-requests/" + c.id + "/" + a,
      {},
      "POST",
      "Decision recorded",
      close,
    );
  return (
    <>
      <a className="back" href="#changes">
        <ArrowLeft size={15} /> Change control
      </a>
      <Heading
        label={p.name}
        sub={
          p.sku +
          "   /   v" +
          b.version +
          " → v" +
          s.version +
          "   /   " +
          (c?.reason || "Specification comparison")
        }
      >
        <StatusPill s={s.status} />
      </Heading>
      {!final && (
        <RoleBanner
          role={count ? "lemon" : warnings ? "bbq" : "honey"}
          kind={"mini " + (count ? "danger" : "pass")}
        >
          <h2>
            {count
              ? count +
                " blocking issue" +
                (count === 1 ? "" : "s") +
                " · Approval paused"
              : scheduled
                ? "Approved for " + day(s.effective_date)
                : blocked
                  ? "Ready to retry activation"
                  : review
                    ? "Ready for approval"
                    : "No blocking issues"}
          </h2>
          <p>
            {count
              ? issues.find((i: Row) => i.severity === "blocking").message
              : "Review the changes before release."}{" "}
            {warnings > 0 && warnings + " review notes."}
          </p>
        </RoleBanner>
      )}
      <section className="panel diff">
        <header>
          <h2>Version comparison</h2>
          <label className="inline">
            <input
              type="checkbox"
              checked={only}
              onChange={(e) => toggle(e.target.checked)}
            />
            Changes only
          </label>
        </header>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Field</th>
                <th>Base · v{b.version}</th>
                <th>Revision · v{s.version}</th>
                <th>Validation</th>
              </tr>
            </thead>
            <tbody>
              {diff
                .filter((r: Row) => !only || r.change_type !== "unchanged")
                .map((r: Row) => (
                  <DiffRow r={r} key={r.field} />
                ))}
            </tbody>
          </table>
        </div>
        <div className="actions">
          <div>
            <b>Effective {day(s.effective_date)}</b>
            <small>
              {s.approved_by
                ? "Approved by " + s.approved_by
                : "Requested by " + s.created_by}
            </small>
          </div>
          {editable && (
            <button onClick={() => show("edit")}>
              <PenLine size={15} />
              Edit revision
            </button>
          )}
          {editable && (
            <button
              onClick={() =>
                act(
                  "/specifications/" + id + "/validate",
                  {},
                  "POST",
                  "Validation refreshed",
                )
              }
              disabled={busy}
            >
              <RefreshCw size={15} />
              Validate
            </button>
          )}
          {(review || blocked) && (
            <button
              disabled={busy}
              className="reject"
              onClick={() => show("reject")}
            >
              Reject
            </button>
          )}
          {review && (
            <button disabled={busy} onClick={() => show("request-changes")}>
              Request changes
            </button>
          )}
          {s.status === "DRAFT" && (
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                act(
                  "/specifications/" + id + "/submit",
                  {},
                  "POST",
                  "Submission checked",
                )
              }
            >
              Submit for review
            </button>
          )}
          {(review || (count > 0 && !final && !blocked)) && (
            <button
              title={count ? "Resolve blocking issues first" : "Approve"}
              className="primary"
              disabled={busy || !!count || !review}
              onClick={() => decision("approve")}
            >
              <Check size={17} />
              Approve
            </button>
          )}
          {(blocked || scheduled) && (
            <button
              disabled={busy}
              onClick={() => act("/admin/run-activation-check")}
            >
              Run activation check
            </button>
          )}
          {final && (
            <>
              <a className="button" href={"#products/" + p.id + "/3"}>
                Version history
              </a>
              <a className="primary" href={"#audit//" + s.id}>
                View audit trail <ArrowRight size={16} />
              </a>
            </>
          )}
        </div>
      </section>
      {open === "edit" && (
        <Modal name={"Edit " + p.sku + " · v" + s.version} close={close}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const payload = {
                ...Object.fromEntries(f),
                ingredients: csv(f.get("ingredients")),
                allergens: csv(f.get("allergens")),
                sites: f.getAll("sites"),
                sodium_mg: f.get("sodium_mg") || null,
                net_weight_g: f.get("net_weight_g") || null,
                updated_at: s.updated_at,
              };
              act(
                "/specifications/" + id,
                payload,
                "PATCH",
                "Draft saved",
                close,
              );
            }}
          >
            <label>
              Ingredients · comma separated
              <input
                name="ingredients"
                defaultValue={data.ingredients.join(", ")}
              />
            </label>
            <label>
              Allergens · comma separated
              <input
                name="allergens"
                defaultValue={data.allergens?.join(", ")}
              />
            </label>
            <div className="pair">
              {[
                "sodium_mg",
                "net_weight_g",
                "label_version",
                "effective_date",
              ].map((k) => (
                <label key={k}>
                  {fields[k]}
                  <input
                    name={k}
                    type={
                      k === "effective_date"
                        ? "date"
                        : k === "label_version"
                          ? "text"
                          : "number"
                    }
                    step="any"
                    required={k === "effective_date"}
                    defaultValue={
                      k === "effective_date" ? s.effective_date : data[k]
                    }
                  />
                </label>
              ))}
            </div>
            <fieldset>
              <legend>Manufacturing sites</legend>
              {summary.sites.map((x: string) => (
                <label key={x} className="inline">
                  <input
                    type="checkbox"
                    name="sites"
                    value={x}
                    defaultChecked={data.sites.includes(x)}
                  />
                  {x}
                </label>
              ))}
            </fieldset>
            <label>
              Reason for change
              <input
                required
                name="reason"
                defaultValue={c?.reason || "Update product specification"}
              />
            </label>
            <button className="primary" disabled={busy}>
              Save draft
            </button>
          </form>
        </Modal>
      )}
      {["reject", "request-changes"].includes(open) && (
        <Modal
          name={open === "reject" ? "Reject revision" : "Request changes"}
          close={close}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              act(
                "/change-requests/" + c.id + "/" + open,
                Object.fromEntries(new FormData(e.currentTarget)),
                "POST",
                "Decision recorded",
                close,
              );
            }}
          >
            <label>
              Reviewer comment
              <textarea required name="comment" />
            </label>
            <button disabled={busy} className="primary">
              Confirm decision
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
