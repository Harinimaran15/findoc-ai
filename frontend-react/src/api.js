// Same-origin "/api" in dev (Vite proxy) and in Docker (nginx proxy). Set VITE_API_BASE for separate hosting.
export const BASE = import.meta.env.VITE_API_BASE || "/api";
const JSON_HEADERS = { "Content-Type": "application/json" };

async function call(path, opts = {}) {
  const r = await fetch(BASE + path, opts);
  if (!r.ok) {
    let detail = r.statusText;
    try {
      detail = (await r.json()).detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return r;
}

export const listInvoices = async () => (await call("/invoices")).json();
export const getInvoice = async (id) => (await call(`/invoices/${id}`)).json();

export const uploadInvoice = async (file) => {
  const form = new FormData();
  form.append("file", file);
  return (await call("/invoices", { method: "POST", body: form })).json();
};

export const saveInvoice = async (id, body) =>
  (await call(`/invoices/${id}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(body) })).json();

export const deleteInvoice = (id) => call(`/invoices/${id}`, { method: "DELETE" });

export const ask = async (question, document_id) =>
  (await call("/ask", { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ question, document_id }) })).json();

export const exportUrl = (kind) => `${BASE}/invoices/export.${kind}`;
