import { Component, ReactNode, useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Boxes,
  GitPullRequest,
  Files,
  History,
  Leaf,
  ChevronDown,
  Database,
  RefreshCw,
  CheckCircle2,
  X,
} from "lucide-react";
import "@fontsource-variable/dm-sans/index.css";
import "@fontsource-variable/fraunces/index.css";
import "./style.css";
import { api, day, Row, Ctx } from "./components/ui";
import Dashboard from "./pages/Dashboard";
import Products from "./pages/Products";
import ChangeControl from "./pages/ChangeControl";
import SupplierDocs from "./pages/SupplierDocs";
import AuditTrail from "./pages/AuditTrail";
const nav = [
  ["dashboard", "Dashboard", LayoutDashboard, Dashboard],
  ["products", "Products & specs", Boxes, Products],
  ["changes", "Change control", GitPullRequest, ChangeControl],
  ["documents", "Supplier docs", Files, SupplierDocs],
  ["audit", "Audit trail", History, AuditTrail],
] as const;
function App() {
  const [path, set] = useState(location.hash.slice(1));
  const [revision, reload] = useState(0),
    [summary, load] = useState<Row>(),
    [busy, lock] = useState(false),
    [actor, who] = useState(localStorage.actor || "Maya Chen"),
    [notice, say] = useState("");
  const [route, id = "", filter = ""] = path.split("/");
  const [key, label, , Page] = nav.find((n) => n[0] === route) || nav[0];
  useEffect(() => {
    window.onhashchange = () => {
      set(location.hash.slice(1));
      window.scrollTo(0, 0);
    };
    return () => {
      window.onhashchange = null;
    };
  }, []);
  useEffect(() => {
    let live = true;
    api("/dashboard/summary")
      .then((s) => live && load(s))
      .catch((e) => say("Error · " + e.message));
    return () => {
      live = false;
    };
  }, [revision, path]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => say(""), 4700);
      return () => clearTimeout(t);
    }
  }, [notice]);
  const act: Ctx["act"] = async (
    url,
    body,
    method = "POST",
    msg = "Changes saved",
    done,
  ) => {
    if (busy) return;
    lock(true);
    try {
      const data = await api(url, method, body);
      say(
        data.activated !== undefined
          ? data.activated + " activated · " + data.blocked + " blocked"
          : msg,
      );
      done?.(data);
    } catch (e: any) {
      say("Error · " + e.message);
    } finally {
      reload((r) => r + 1);
      lock(false);
    }
  };
  return (
    <>
      <aside>
        <a className="logo" href="#dashboard">
          <span>
            <Leaf size={25} />
          </span>
          SpiceSpec
        </a>
        <div className="caption">Workspace</div>
        <nav>
          {nav.map(([k, l, I]) => (
            <a key={k} href={"#" + k} className={key === k ? "selected" : ""}>
              <I size={19} />
              {l}
              {k === "changes" && <em>{summary?.pending}</em>}
            </a>
          ))}
        </nav>
        <div className="foot">
          <Database size={17} />
          <div>
            <b>Demo workspace</b>
            <small>Synthetic data only</small>
          </div>
        </div>
      </aside>
      <main>
        <div className="top">
          <span>
            Quality operations <i>/</i> <b>{label}</b>
          </span>
          <div className="account">
            <span className="date">{day(summary?.today)}</span>
            <span className="avatar">
              {actor.split(" ").map((s: string) => s[0])}
            </span>
            <label>
              {actor}
              <ChevronDown size={14} />
              <select
                aria-label="Demo operator"
                value={actor}
                onChange={(e) => {
                  localStorage.actor = e.target.value;
                  who(e.target.value);
                }}
              >
                {["Maya Chen", "Oliver Park", "Eva Brooks"].map((a) => (
                  <option key={a}>{a}</option>
                ))}
              </select>
            </label>
          </div>
        </div>
        <article>
          {summary ? (
            <Page
              {...{ summary, id, filter, revision, busy, act }}
              key={path}
            />
          ) : (
            <button onClick={() => reload((x) => x + 1)}>
              <RefreshCw size={16} />
              Load workspace
            </button>
          )}
        </article>
      </main>
      {notice && (
        <div
          role="status"
          className={"toast " + (notice.startsWith("Error") ? "error" : "")}
        >
          <CheckCircle2 size={18} />
          {notice}
          <button
            aria-label="Dismiss"
            className="plain"
            onClick={() => say("")}
          >
            <X size={15} />
          </button>
        </div>
      )}
    </>
  );
}
class Boundary extends Component<{ children: ReactNode }> {
  state = { error: "" };
  static getDerivedStateFromError(e: Error) {
    return { error: e.message };
  }
  render() {
    return this.state.error ? (
      <article>
        <h2>{this.state.error}</h2>
        <button
          onClick={() => {
            location.hash = "dashboard";
            location.reload();
          }}
        >
          Return to dashboard
        </button>
      </article>
    ) : (
      this.props.children
    );
  }
}
createRoot(document.getElementById("root")!).render(
  <Boundary>
    <App />
  </Boundary>,
);
