import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import requests
import streamlit as st

import config
from document_processing.errors import DocumentError
from document_processing.preview import preview_image
from document_processing.validators import validate_upload

st.set_page_config(page_title="FinDoc AI", layout="wide")
st.title("FinDoc AI")
st.caption("Upload invoices, review what AI extracted, and ask questions about them.")

TEXT_FIELDS = ["invoice_number", "vendor_name", "invoice_date", "due_date", "gstin", "currency"]
NUM_FIELDS = ["subtotal", "tax_amount", "total_amount"]
ITEM_COLS = ["description", "quantity", "unit_price", "amount"]


def api(method: str, path: str, **kw):
    try:
        r = requests.request(method, config.API_URL + path, timeout=180, **kw)
    except requests.ConnectionError:
        st.error(f"Cannot reach the API at {config.API_URL}. Start it with: uvicorn backend.main:app")
        st.stop()
    if not r.ok:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        st.error(str(detail))
        return None
    return r


def review(doc_id: int):
    r = api("GET", f"/invoices/{doc_id}")
    if not r:
        return
    rec = r.json()
    doc, inv = rec["document"], rec["invoice"]
    st.subheader(doc["filename"])
    st.caption(f"Status: **{doc['status']}** | text read via: {doc['ocr_method']} | uploaded {doc['uploaded_at']}")
    if doc.get("error"):
        st.error(doc["error"])
    if inv is None:
        return

    st.markdown("**Validation results**")
    for i in rec["issues"]:
        (st.error if i["severity"] == "error" else st.warning)(f"**{i['field']}**: {i['message']}")
    if not rec["issues"]:
        st.success("All validation checks passed.")

    with st.form(f"edit-{doc_id}"):
        st.markdown("**Extracted details** (edit anything that is wrong, then save)")
        cols = st.columns(3)
        vals = {}
        for n, f in enumerate(TEXT_FIELDS):
            vals[f] = cols[n % 3].text_input(f.replace("_", " ").title(), inv[f] or "") or None
        for n, f in enumerate(NUM_FIELDS):
            vals[f] = cols[n % 3].number_input(f.replace("_", " ").title(), value=inv[f], step=0.01, format="%.2f")
        edited = st.data_editor(pd.DataFrame(inv["line_items"], columns=ITEM_COLS), num_rows="dynamic", key=f"items-{doc_id}")
        if st.form_submit_button("Save and re-validate", type="primary"):
            rows = edited.astype(object).where(edited.notna(), None).to_dict("records")
            items = [r for r in rows if any(v is not None for v in r.values())]
            if api("PUT", f"/invoices/{doc_id}", json={**vals, "line_items": items}):
                st.rerun()


invoices_resp = api("GET", "/invoices")
invoices = invoices_resp.json() if invoices_resp else []

tab_up, tab_rev, tab_hist, tab_ask = st.tabs(["Upload", "Review", "History", "Ask AI"])

with tab_up:
    up = st.file_uploader("Invoice (PDF, JPG or PNG)", type=["pdf", "png", "jpg", "jpeg"])
    if up:
        data = up.getvalue()
        try:
            st.image(preview_image(data, validate_upload(up.name, data)), width=420)
        except DocumentError as e:
            st.error(str(e))
        else:
            if st.button("Process invoice", type="primary"):
                with st.spinner("Reading text, extracting with Gemini, validating, indexing..."):
                    r = api("POST", "/invoices", files={"file": (up.name, data)})
                if r:
                    st.session_state.current = r.json()["document"]["id"]
                    st.success(f"Processed: status {r.json()['document']['status']}. Open the Review tab.")

with tab_rev:
    if not invoices:
        st.info("No invoices yet.")
    else:
        ids = [i["document_id"] for i in invoices]
        current = st.session_state.get("current")
        choice = st.selectbox(
            "Invoice", ids, index=ids.index(current) if current in ids else 0,
            format_func=lambda i: next(f"#{x['document_id']} {x['filename']} ({x['status']})" for x in invoices if x["document_id"] == i),
        )
        review(choice)

with tab_hist:
    if invoices:
        st.dataframe(pd.DataFrame(invoices), use_container_width=True, hide_index=True)
        csv = api("GET", "/invoices/export.csv")
        if csv:
            st.download_button("Download CSV report", csv.content, "invoices.csv", "text/csv")
        to_delete = st.selectbox("Delete an invoice", [None] + [i["document_id"] for i in invoices],
                                 format_func=lambda i: "-" if i is None else f"#{i}")
        if to_delete and st.button("Delete"):
            if api("DELETE", f"/invoices/{to_delete}"):
                st.session_state.pop("current", None)
                st.rerun()
    else:
        st.info("No invoices yet.")

with tab_ask:
    st.caption("Try: What is the total amount? / Who is the vendor? / Summarize this invoice. / Which invoices are from Acme?")
    scope = st.selectbox("Search in", [None] + [i["document_id"] for i in invoices],
                         format_func=lambda i: "All invoices" if i is None else f"#{i}")
    q = st.text_input("Your question")
    if q and st.button("Ask", type="primary"):
        with st.spinner("Searching and asking Gemini..."):
            r = api("POST", "/ask", json={"question": q, "document_id": scope})
        if r:
            st.write(r.json()["answer"])
            with st.expander("Sources used"):
                for s in r.json()["sources"]:
                    st.markdown(f"**{s['filename']}** (chunk {s['chunk_index']}, score {s['score']:.2f})")
                    st.text(s["text"])
