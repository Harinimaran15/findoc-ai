import { useEffect, useMemo, useState } from "react";
import * as api from "./api";

const TEXT_FIELDS = ["invoice_number", "vendor_name", "invoice_date", "due_date", "gstin", "currency"];
const NUM_FIELDS = ["subtotal", "tax_amount", "total_amount"];
const label = (s) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const toNum = (v) => (v === "" || v == null ? null : Number(v));
const toStr = (v) => (v === "" || v == null ? null : v);

function Message({ msg }) {
  return msg ? <p className={msg.ok ? "ok" : "err"}>{msg.text}</p> : null;
}

function Upload({ onDone }) {
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const preview = useMemo(() => (file && file.type.startsWith("image/") ? URL.createObjectURL(file) : null), [file]);

  const submit = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const rec = await api.uploadInvoice(file);
      onDone(rec.document.id);
      setMsg({ ok: true, text: `Processed. Status: ${rec.document.status}. Open the Review tab.` });
    } catch (e) {
      setMsg({ ok: false, text: e.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <h2>Upload an invoice</h2>
      <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files[0] || null)} />
      <button disabled={!file || busy} onClick={submit}>
        {busy ? "Reading, extracting, validating..." : "Process invoice"}
      </button>
      {preview && <img className="preview" src={preview} alt="Uploaded invoice preview" />}
      <Message msg={msg} />
    </section>
  );
}

function Review({ invoices, current, setCurrent, onChanged }) {
  const [rec, setRec] = useState(null);
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState(null);

  useEffect(() => {
    if (current == null) return;
    api
      .getInvoice(current)
      .then((r) => {
        setRec(r);
        setForm(r.invoice);
        setMsg(null);
      })
      .catch((e) => setMsg({ ok: false, text: e.message }));
  }, [current]);

  if (!invoices.length) return <p>No invoices yet.</p>;

  const set = (k, v) => setForm({ ...form, [k]: v });
  const setItem = (i, k, v) => set("line_items", form.line_items.map((li, j) => (j === i ? { ...li, [k]: v } : li)));

  const save = async () => {
    const body = {
      ...Object.fromEntries(TEXT_FIELDS.map((k) => [k, toStr(form[k])])),
      ...Object.fromEntries(NUM_FIELDS.map((k) => [k, toNum(form[k])])),
      line_items: form.line_items.map((li) => ({
        description: toStr(li.description),
        quantity: toNum(li.quantity),
        unit_price: toNum(li.unit_price),
        amount: toNum(li.amount),
      })),
    };
    try {
      const r = await api.saveInvoice(current, body);
      setRec(r);
      setForm(r.invoice);
      setMsg({ ok: true, text: "Saved and re-validated." });
      onChanged();
    } catch (e) {
      setMsg({ ok: false, text: e.message });
    }
  };

  return (
    <section>
      <h2>Review and correct</h2>
      <select value={current ?? ""} onChange={(e) => setCurrent(Number(e.target.value))}>
        {invoices.map((i) => (
          <option key={i.document_id} value={i.document_id}>
            #{i.document_id} {i.filename} ({i.status})
          </option>
        ))}
      </select>
      <Message msg={msg} />
      {rec && (
        <>
          <p className="muted">
            Status: <b>{rec.document.status}</b> | text via {rec.document.ocr_method} | uploaded {rec.document.uploaded_at}
          </p>
          {rec.document.error && <p className="err">{rec.document.error}</p>}
          <h3>Validation results</h3>
          {rec.issues.length === 0 && rec.invoice && <p className="ok">All validation checks passed.</p>}
          <ul className="issues">
            {rec.issues.map((i, n) => (
              <li key={n} className={i.severity === "error" ? "err" : "warn"}>
                <b>{i.field}</b>: {i.message}
              </li>
            ))}
          </ul>
        </>
      )}
      {form && (
        <>
          <h3>Extracted details</h3>
          <div className="grid">
            {TEXT_FIELDS.map((k) => (
              <label key={k}>
                {label(k)}
                <input value={form[k] ?? ""} onChange={(e) => set(k, e.target.value)} />
              </label>
            ))}
            {NUM_FIELDS.map((k) => (
              <label key={k}>
                {label(k)}
                <input type="number" step="0.01" value={form[k] ?? ""} onChange={(e) => set(k, e.target.value)} />
              </label>
            ))}
          </div>
          <h3>Line items</h3>
          <table>
            <thead>
              <tr>
                <th>Description</th>
                <th>Qty</th>
                <th>Unit price</th>
                <th>Amount</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {form.line_items.map((li, i) => (
                <tr key={i}>
                  <td><input value={li.description ?? ""} onChange={(e) => setItem(i, "description", e.target.value)} /></td>
                  <td><input type="number" step="any" value={li.quantity ?? ""} onChange={(e) => setItem(i, "quantity", e.target.value)} /></td>
                  <td><input type="number" step="0.01" value={li.unit_price ?? ""} onChange={(e) => setItem(i, "unit_price", e.target.value)} /></td>
                  <td><input type="number" step="0.01" value={li.amount ?? ""} onChange={(e) => setItem(i, "amount", e.target.value)} /></td>
                  <td><button onClick={() => set("line_items", form.line_items.filter((_, j) => j !== i))}>Remove</button></td>
                </tr>
              ))}
            </tbody>
          </table>
          <button onClick={() => set("line_items", [...form.line_items, {}])}>Add line item</button>{" "}
          <button className="primary" onClick={save}>Save and re-validate</button>
        </>
      )}
    </section>
  );
}

function History({ invoices, onChanged, onOpen }) {
  const remove = async (id) => {
    if (!window.confirm(`Delete invoice #${id}?`)) return;
    await api.deleteInvoice(id);
    onChanged();
  };
  return (
    <section>
      <h2>Invoice history</h2>
      <p>
        <a href={api.exportUrl("csv")}>Download CSV</a> | <a href={api.exportUrl("xlsx")}>Download Excel</a>
      </p>
      {!invoices.length ? (
        <p>No invoices yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th><th>File</th><th>Status</th><th>Vendor</th><th>Invoice no.</th>
              <th>Total</th><th>Issues</th><th />
            </tr>
          </thead>
          <tbody>
            {invoices.map((i) => (
              <tr key={i.document_id}>
                <td>{i.document_id}</td>
                <td>{i.filename}</td>
                <td>{i.status}</td>
                <td>{i.vendor_name}</td>
                <td>{i.invoice_number}</td>
                <td>{i.total_amount} {i.currency}</td>
                <td>{i.issue_count}</td>
                <td>
                  <button onClick={() => onOpen(i.document_id)}>Review</button>{" "}
                  <button onClick={() => remove(i.document_id)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function Ask({ invoices }) {
  const [q, setQ] = useState("");
  const [scope, setScope] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      setRes(await api.ask(q, scope === "" ? null : Number(scope)));
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <h2>Ask about your invoices</h2>
      <p className="muted">Try: What is the total amount? / Who is the vendor? / Summarize this invoice.</p>
      <form onSubmit={submit}>
        <select value={scope} onChange={(e) => setScope(e.target.value)}>
          <option value="">All invoices</option>
          {invoices.map((i) => (
            <option key={i.document_id} value={i.document_id}>#{i.document_id} {i.filename}</option>
          ))}
        </select>{" "}
        <input className="wide" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Your question" />{" "}
        <button className="primary" disabled={!q.trim() || busy}>{busy ? "Thinking..." : "Ask"}</button>
      </form>
      <Message msg={msg} />
      {res && (
        <>
          <p className="answer">{res.answer}</p>
          <details>
            <summary>Sources used ({res.sources.length})</summary>
            {res.sources.map((s, n) => (
              <div key={n} className="source">
                <b>{s.filename}</b> (chunk {s.chunk_index}, score {s.score.toFixed(2)})
                <pre>{s.text}</pre>
              </div>
            ))}
          </details>
        </>
      )}
    </section>
  );
}

export default function App() {
  const [tab, setTab] = useState("upload");
  const [invoices, setInvoices] = useState([]);
  const [current, setCurrent] = useState(null);
  const [error, setError] = useState(null);

  const refresh = () =>
    api.listInvoices().then((l) => { setInvoices(l); setError(null); })
      .catch((e) => setError(`Cannot load invoices: ${e.message}`));

  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    if (current == null && invoices.length) setCurrent(invoices[0].document_id);
  }, [invoices, current]);

  const processed = (id) => { setCurrent(id); refresh(); };
  const open = (id) => { setCurrent(id); setTab("review"); };

  return (
    <main>
      <h1>FinDoc AI</h1>
      <p className="muted">Upload invoices, review what AI extracted, and ask questions about them.</p>
      {error && <p className="err">{error}</p>}
      <nav>
        {["upload", "review", "history", "ask"].map((t) => (
          <button key={t} className={tab === t ? "tab active" : "tab"} onClick={() => setTab(t)}>
            {t === "ask" ? "Ask AI" : label(t)}
          </button>
        ))}
      </nav>
      {tab === "upload" && <Upload onDone={processed} />}
      {tab === "review" && <Review invoices={invoices} current={current} setCurrent={setCurrent} onChanged={refresh} />}
      {tab === "history" && <History invoices={invoices} onChanged={refresh} onOpen={open} />}
      {tab === "ask" && <Ask invoices={invoices} />}
    </main>
  );
}
