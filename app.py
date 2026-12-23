import streamlit as st
import sqlite3
import pandas as pd
import re
import json
import hashlib
import os
from io import BytesIO
from datetime import datetime
from decimal import Decimal, InvalidOperation

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import fitz  # PyMuPDF: renders scanned PDF pages for OCR
except ImportError:
    fitz = None

try:
    import pytesseract
    from PIL import Image
except ImportError:
    pytesseract = None
    Image = None


# ============================================================
# PAGE CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="Invoice Reader AI",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "invoices.db")

st.title("📄 Invoice Reader AI")
st.caption("Invoice extraction • rule-based verification • duplicate prevention • human approval")
st.info(
    "Demo notice: this app extracts text and applies transparent checks. "
    "It does not prove that an invoice is genuine, and it does not initiate payments."
)


# ============================================================
# DATABASE AND MIGRATIONS
# ============================================================
# ============================================================
# DATABASE CONNECTION AND MIGRATION
# ============================================================

def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database():
    with connect_db() as conn:

        # Create invoices table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vendor TEXT NOT NULL,
                invoice_number TEXT NOT NULL,
                invoice_date TEXT,
                due_date TEXT,
                subtotal REAL,
                tax REAL,
                total REAL,
                verification_status TEXT NOT NULL DEFAULT 'Pending Review',
                approval_status TEXT NOT NULL DEFAULT 'Pending Review',
                uploaded_at TEXT,
                source_filename TEXT,
                file_sha256 TEXT,
                line_items_json TEXT DEFAULT '[]',
                review_notes TEXT DEFAULT ''
            )
        """)

        # Create duplicate attempts table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS duplicate_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vendor TEXT,
                invoice_number TEXT,
                file_sha256 TEXT,
                source_filename TEXT,
                reason TEXT,
                attempted_at TEXT
            )
        """)

        # Check existing invoice columns
        existing = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(invoices)"
            ).fetchall()
        }

        # Add missing invoice columns
        migrations = {
            "vendor": "TEXT",
            "invoice_number": "TEXT",
            "invoice_date": "TEXT",
            "due_date": "TEXT",
            "subtotal": "REAL",
            "tax": "REAL",
            "total": "REAL",
            "verification_status": "TEXT NOT NULL DEFAULT 'Pending Review'",
            "approval_status": "TEXT NOT NULL DEFAULT 'Pending Review'",
            "uploaded_at": "TEXT",
            "source_filename": "TEXT",
            "file_sha256": "TEXT",
            "line_items_json": "TEXT DEFAULT '[]'",
            "review_notes": "TEXT DEFAULT ''"
        }

        for column, sql_type in migrations.items():
            if column not in existing:
                conn.execute(
                    f'ALTER TABLE invoices ADD COLUMN "{column}" {sql_type}'
                )

        # Check duplicate attempts columns
        duplicate_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(duplicate_attempts)"
            ).fetchall()
        }

        duplicate_migrations = {
            "file_sha256": "TEXT",
            "source_filename": "TEXT",
            "reason": "TEXT",
            "attempted_at": "TEXT"
        }

        for column, sql_type in duplicate_migrations.items():
            if column not in duplicate_columns:
                conn.execute(
                    f'ALTER TABLE duplicate_attempts ADD COLUMN "{column}" {sql_type}'
                )

        # Create unique invoice index
        try:
            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS unique_vendor_invoice
                ON invoices (
                    LOWER(TRIM(vendor)),
                    LOWER(TRIM(invoice_number))
                )
            """)
        except sqlite3.IntegrityError:
            pass


# Initialize database
setup_database()


# ============================================================
# GENERAL HELPERS
# ============================================================
def normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def money_to_float(value):
    if value is None:
        return None
    cleaned = str(value).strip()
    cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"(?i)(?:₹|INR|Rs\.?)", "", cleaned)
    cleaned = re.sub(r"[^\d.\-]", "", cleaned)
    if not cleaned or cleaned in {".", "-", "-."}:
        return None
    try:
        return float(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        return None


def parse_date(value):
    value = normalize_text(value)

    if not value:
        return None

    # Remove common labels and unwanted characters
    value = re.sub(
        r"(?i)^(invoice date|bill date|date)\s*[:#-]?\s*",
        "",
        value
    )

    value = value.strip().replace(",", "")

    formats = [
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d",
        "%d/%b/%Y",
        "%m/%d/%Y",
        "%d.%m.%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%Y/%m/%d",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue

    # Extract date if PDF text contains extra characters
    match = re.search(
        r"\b(\d{1,2}[-/ ](?:[A-Za-z]{3,9}|\d{1,2})[-/ ]\d{4}|\d{4}-\d{2}-\d{2})\b",
        value
    )

    if match:
        for fmt in formats:
            try:
                return datetime.strptime(match.group(1), fmt).date()
            except ValueError:
                continue

    return None

def find_labeled_value(text, labels):

    lines = text.splitlines()

    for i, line in enumerate(lines):

        for label in labels:

            match = re.search(
                rf"(?i)^\s*{label}\s*(?:[:#-]\s*|\s+)?(.*?)\s*$",
                line
            )

            if match:
                value = match.group(1).strip(" :-\t")

                if value:
                    return value

                # If value is on the next line
                if i + 1 < len(lines):
                    next_value = lines[i + 1].strip()

                    if next_value:
                        return next_value

    return ""


def find_amount_after_label(text, labels):
    for label in labels:
        pattern = re.compile(
            rf"(?im)^\s*{label}\s*(?:\([^)]+\))?\s*[:\-]?\s*"
            rf"(?:₹|INR|Rs\.?)?\s*([0-9][0-9,]*(?:\.[0-9]{{1,2}})?)\s*$"
        )
        match = pattern.search(text)
        if match:
            return money_to_float(match.group(1))
    return None


def file_hash(file_bytes):
    return hashlib.sha256(file_bytes).hexdigest()


# ============================================================
# PDF TEXT EXTRACTION + OPTIONAL OCR
# ============================================================
def extract_pdf_text(file_bytes, use_ocr=True):
    """First try embedded PDF text. If it is absent, try OCR if installed."""
    text_parts = []
    extraction_method = "Embedded PDF text"

    if PdfReader is not None:
        try:
            reader = PdfReader(BytesIO(file_bytes))
            for page in reader.pages:
                text_parts.append(page.extract_text() or "")
        except Exception:
            text_parts = []

    extracted = "\n".join(text_parts).strip()
    if extracted:
        return extracted, extraction_method, ""

    if not use_ocr:
        return "", "Not available", "No embedded text was found."

    if fitz is None or pytesseract is None or Image is None:
        return "", "OCR unavailable", (
            "This looks like a scanned/image PDF. Install the OCR packages "
            "and the Tesseract application, then restart the app."
        )

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        ocr_pages = []
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.open(BytesIO(pix.tobytes("png")))
            ocr_pages.append(pytesseract.image_to_string(image))
        doc.close()
        extracted = "\n".join(ocr_pages).strip()
        if extracted:
            return extracted, "OCR (Tesseract)", ""
        return "", "OCR (Tesseract)", "OCR ran, but no readable text was detected."
    except Exception as exc:
        return "", "OCR error", (
            "OCR could not run. Check that Tesseract OCR is installed and "
            f"configured. Technical detail: {exc}"
        )


# ============================================================
# INVOICE PARSING
# ============================================================
def parse_invoice(text):
    vendor = find_labeled_value(
        text, [r"Vendor(?:\s+Name)?", r"Supplier(?:\s+Name)?", r"From"]
    )
    invoice_number = find_labeled_value(
        text, [r"Invoice\s*(?:Number|No\.?|#)", r"Bill\s*(?:Number|No\.?|#)"]
    )
    invoice_date = find_labeled_value(text, [r"Invoice\s*Date", r"Bill\s*Date"])
    due_date = find_labeled_value(text, [r"Due\s*Date", r"Payment\s*Due\s*Date"])

    subtotal = find_amount_after_label(text, [r"Sub\s*Total", r"Subtotal"])
    tax = find_amount_after_label(text, [r"Tax", r"GST", r"VAT"])
    total = find_amount_after_label(
        text, [r"Grand\s*Total", r"Invoice\s*Total", r"Total\s*Amount", r"Total"]
    )

    items = parse_line_items(text)

    # If subtotal is absent but line items are present, calculate a suggested subtotal.
    if subtotal is None and items:
        subtotal = round(sum(x["Amount"] for x in items), 2)

    # If total is absent, do not silently invent a final total.
    return {
        "vendor": vendor,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "due_date": due_date,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "items": items,
    }


def parse_line_items(text):
    """
    Recognizes common text-PDF rows:
    A4 copy paper (ream) 10 250.00 2500.00
    Description | Qty | Unit price | Amount
    OCR layouts can vary, so the clerk must check the results.
    """
    items = []
    row_pattern = re.compile(
        r"(?m)^\s*(.+?)\s+(\d+(?:\.\d+)?)\s+"
        r"(?:₹|INR|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)\s+"
        r"(?:₹|INR|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)\s*$",
        re.IGNORECASE,
    )
    ignored = re.compile(
        r"(?i)^(subtotal|sub total|tax|gst|vat|total|grand total|invoice total)$"
    )
    for match in row_pattern.finditer(text):
        description = normalize_text(match.group(1))
        if not description or ignored.match(description):
            continue
        qty = money_to_float(match.group(2))
        unit_price = money_to_float(match.group(3))
        amount = money_to_float(match.group(4))
        if qty is None or unit_price is None or amount is None:
            continue
        items.append({
            "Description": description,
            "Quantity": qty,
            "Unit Price": unit_price,
            "Amount": amount,
        })
    return items


# ============================================================
# DUPLICATE CHECKS AND DATABASE OPERATIONS
# ============================================================
def find_duplicate(vendor, invoice_number, sha):
    with connect_db() as conn:
        if sha:
            row = conn.execute(
                "SELECT id FROM invoices WHERE file_sha256 = ? LIMIT 1", (sha,)
            ).fetchone()
            if row:
                return True, "The exact same PDF file has already been saved."
        if vendor.strip() and invoice_number.strip():
            row = conn.execute("""
                SELECT id FROM invoices
                WHERE LOWER(TRIM(vendor)) = LOWER(TRIM(?))
                AND LOWER(TRIM(invoice_number)) = LOWER(TRIM(?))
                LIMIT 1
            """, (vendor, invoice_number)).fetchone()
            if row:
                return True, "This vendor + invoice number already exists."
    return False, ""


def record_duplicate(vendor, invoice_number, sha, filename, reason):
    with connect_db() as conn:
        conn.execute("""
            INSERT INTO duplicate_attempts
            (vendor, invoice_number, file_sha256, source_filename, reason, attempted_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            vendor, invoice_number, sha, filename, reason,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))


def save_invoice(data):
    try:
        with connect_db() as conn:
            conn.execute("""
                INSERT INTO invoices (
                    vendor, invoice_number, invoice_date, due_date,
                    subtotal, tax, total, verification_status,
                    approval_status, uploaded_at, source_filename,
                    file_sha256, line_items_json, review_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending Review', ?, ?, ?, ?, '')
            """, (
                data["vendor"], data["invoice_number"], data["invoice_date"],
                data["due_date"], data["subtotal"], data["tax"], data["total"],
                data["verification_status"],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                data["source_filename"], data["file_sha256"],
                json.dumps(data["items"], ensure_ascii=False),
            ))
        return True, ""
    except sqlite3.IntegrityError:
        return False, "A record with this vendor and invoice number already exists."
    except Exception as exc:
        return False, str(exc)


def load_table(query):
    with connect_db() as conn:
        return pd.read_sql_query(query, conn)


def update_review(invoice_id, status, notes):
    with connect_db() as conn:
        conn.execute(
            "UPDATE invoices SET approval_status = ?, review_notes = ? WHERE id = ?",
            (status, notes, int(invoice_id)),
        )


# ============================================================
# VERIFICATION
# ============================================================
def verify_invoice(vendor, number, invoice_date_text, due_date_text,
                   subtotal, tax, total, items):
    checks = []
    inv_date = parse_date(invoice_date_text)
    due_date = parse_date(due_date_text)

    checks.append(("Vendor name is present", bool(vendor.strip())))
    checks.append(("Invoice number is present", bool(number.strip())))
    checks.append(("Invoice date is valid", inv_date is not None))
    checks.append((
        "Due date is valid or not provided",
        not due_date_text.strip() or due_date is not None
    ))

    if inv_date and due_date:
        checks.append(("Due date is on/after invoice date", due_date >= inv_date))

    amounts_present = subtotal is not None and tax is not None and total is not None
    checks.append(("Subtotal, tax and total are available", amounts_present))

    if amounts_present:
        checks.append((
            "Subtotal + tax equals total",
            abs((float(subtotal) + float(tax)) - float(total)) <= 0.02
        ))

    if items:
        line_math_ok = all(
            abs(float(row["Quantity"]) * float(row["Unit Price"]) -
                float(row["Amount"])) <= 0.02
            for row in items
        )
        checks.append(("Each line item amount is correct", line_math_ok))
        if subtotal is not None:
            line_sum = sum(float(row["Amount"]) for row in items)
            checks.append((
                "Line item amounts equal subtotal",
                abs(line_sum - float(subtotal)) <= 0.02
            ))
    else:
        checks.append(("Line items extracted (manual review required)", False))

    all_passed = all(ok for _, ok in checks)
    required = bool(vendor.strip() and number.strip() and inv_date and
                    total is not None and float(total) > 0)
    status = "Verified" if all_passed and required else "Pending Review"
    return checks, status, inv_date, due_date


# ============================================================
# SIDEBAR
# ============================================================
page = st.sidebar.radio(
    "Navigation",
    ["Upload Invoice", "Dashboard", "Invoice History", "Human Review", "Duplicate Attempts"],
)
st.sidebar.caption("All invoices remain Pending Review until a human reviewer approves them.")


# ============================================================
# UPLOAD PAGE
# ============================================================
if page == "Upload Invoice":
    st.header("📤 Upload supplier invoice")
    uploaded = st.file_uploader("Choose a PDF invoice", type=["pdf"])

    if uploaded:
        file_bytes = uploaded.getvalue()
        sha = file_hash(file_bytes)
        st.caption(f"File: {uploaded.name} • SHA-256: {sha[:16]}…")

        with st.spinner("Reading PDF and checking whether OCR is needed..."):
            raw_text, method, extraction_warning = extract_pdf_text(file_bytes)

        st.caption(f"Extraction method: {method}")
        if extraction_warning:
            st.warning(extraction_warning)

        if not raw_text:
            st.error("No text could be extracted. You can still use the app, but this file needs manual data entry or OCR setup.")
            raw_text = ""

        parsed = parse_invoice(raw_text)

        # Store defaults once per uploaded file so Streamlit reruns do not reset edits.
        current_key = f"{uploaded.name}:{sha}"
        if st.session_state.get("active_upload_key") != current_key:
            st.session_state["active_upload_key"] = current_key
            st.session_state["parsed_defaults"] = parsed

        defaults = st.session_state["parsed_defaults"]

        st.subheader("📋 Extracted invoice details — check and edit these")
        left, right = st.columns(2)
        with left:
            vendor = st.text_input("Vendor name", value=defaults["vendor"], key="vendor_input")
            invoice_number = st.text_input("Invoice number", value=defaults["invoice_number"], key="number_input")
            invoice_date = st.text_input("Invoice date", value=defaults["invoice_date"], key="date_input")
        with right:
            due_date = st.text_input("Due date", value=defaults["due_date"], key="due_input")
            subtotal_default = float(defaults["subtotal"] or 0.0)
            tax_default = float(defaults["tax"] or 0.0)
            total_default = float(defaults["total"] or 0.0)
            subtotal = st.number_input("Subtotal (₹)", min_value=0.0, value=subtotal_default, step=0.01, format="%.2f", key="subtotal_input")
            tax = st.number_input("Tax (₹)", min_value=0.0, value=tax_default, step=0.01, format="%.2f", key="tax_input")
            total = st.number_input("Invoice total (₹)", min_value=0.0, value=total_default, step=0.01, format="%.2f", key="total_input")

        st.subheader("🧾 Extracted line items")
        initial_items = defaults["items"]
        if initial_items:
            edited_df = st.data_editor(
                pd.DataFrame(initial_items),
                num_rows="dynamic",
                use_container_width=True,
                hide_index=True,
                key="line_items_editor",
                column_config={
                    "Description": st.column_config.TextColumn("Description", required=True),
                    "Quantity": st.column_config.NumberColumn("Quantity", min_value=0.0, required=True),
                    "Unit Price": st.column_config.NumberColumn("Unit price (₹)", min_value=0.0, format="%.2f"),
                    "Amount": st.column_config.NumberColumn("Amount (₹)", min_value=0.0, format="%.2f"),
                },
            )
            items = edited_df.fillna(0).to_dict("records")
            items = [{
                "Description": normalize_text(x.get("Description", "")),
                "Quantity": float(x.get("Quantity", 0) or 0),
                "Unit Price": float(x.get("Unit Price", 0) or 0),
                "Amount": float(x.get("Amount", 0) or 0),
            } for x in items if normalize_text(x.get("Description", ""))]
        else:
            st.warning("No line items were detected. Add them manually below if you can read them from the invoice.")
            blank = pd.DataFrame([{
                "Description": "", "Quantity": 0.0, "Unit Price": 0.0, "Amount": 0.0
            }])
            edited_df = st.data_editor(blank, num_rows="dynamic", use_container_width=True, hide_index=True, key="manual_items_editor")
            items = [{
    "Description": normalize_text(x.get("Description", "")),
    "Quantity": float(x.get("Quantity", 0) or 0),
    "Unit Price": float(x.get("Unit Price", 0) or 0),
    "Amount": float(x.get("Amount", 0) or 0),
} for x in edited_df.fillna(0).to_dict("records")
    if normalize_text(x.get("Description", ""))]

        checks, verification_status, inv_date, due = verify_invoice(
            vendor, invoice_number, invoice_date, due_date,
            subtotal, tax, total, items
        )

        st.subheader("🔍 Verification results")
        for label, passed in checks:
            if passed:
                st.success(f"✅ {label}")
            else:
                st.error(f"❌ {label}")

        if verification_status == "Verified":
            st.success("Verification status: VERIFIED — automated checks passed.")
        else:
            st.warning("Verification status: PENDING HUMAN REVIEW — one or more checks failed or required information is missing.")

        st.subheader("🔁 Duplicate invoice check")
        duplicate, duplicate_reason = find_duplicate(vendor, invoice_number, sha)
        if duplicate:
            st.error(f"Duplicate detected: {duplicate_reason}")
        else:
            st.success("No matching saved invoice found.")

        st.subheader("👤 Human review")
        st.write("Even when all automated checks pass, a human must compare the extracted values with the original PDF before approval.")

        with st.expander("View extracted PDF text (debugging)"):
            st.text_area("PDF text", raw_text, height=220, disabled=True)

        if st.button("💾 Save invoice as Pending Review", type="primary", use_container_width=True):
            if duplicate:
                record_duplicate(vendor, invoice_number, sha, uploaded.name, duplicate_reason)
                st.error("Duplicate attempt recorded. The invoice was not saved.")
            elif not vendor.strip() or not invoice_number.strip():
                st.error("Vendor name and invoice number are required.")
            elif inv_date is None:
                st.error("Enter a valid invoice date (for example 18-Dec-2026 or 18/12/2026).")
            elif total <= 0:
                st.error("Enter a positive invoice total.")
            else:
                payload = {
                    "vendor": vendor.strip(),
                    "invoice_number": invoice_number.strip(),
                    "invoice_date": inv_date.isoformat(),
                    "due_date": due.isoformat() if due else "",
                    "subtotal": float(subtotal),
                    "tax": float(tax),
                    "total": float(total),
                    "verification_status": verification_status,
                    "source_filename": uploaded.name,
                    "file_sha256": sha,
                    "items": items,
                }
                ok, message = save_invoice(payload)
                if ok:
                    st.success("Saved successfully. Approval status is Pending Review.")
                    st.session_state.pop("active_upload_key", None)
                    st.rerun()
                else:
                    record_duplicate(vendor, invoice_number, sha, uploaded.name, message)
                    st.error(f"Could not save: {message}")


# ============================================================
# DASHBOARD
# ============================================================
# ============================================================
# DASHBOARD
# ============================================================
elif page == "Dashboard":
    st.header("📊 Dashboard")

    df = load_table("SELECT * FROM invoices ORDER BY id DESC")
    dup = load_table("SELECT * FROM duplicate_attempts ORDER BY id DESC")

    total_count = len(df)

    # Handle missing columns safely
    for column in ["verification_status", "approval_status"]:
        if column not in df.columns:
            df[column] = ""

    verified_count = int(
        (df["verification_status"] == "Verified").sum()
    )

    pending_count = int(
        (df["approval_status"] == "Pending Review").sum()
    )

    approved_count = int(
        (df["approval_status"] == "Approved").sum()
    )

    rejected_count = int(
        (df["approval_status"] == "Rejected").sum()
    )

    # Dashboard metrics
    a, b, c = st.columns(3)
    a.metric("Saved invoices", total_count)
    b.metric("Verification passed", verified_count)
    c.metric("Awaiting human review", pending_count)

    d, e, f = st.columns(3)
    d.metric("Approved", approved_count)
    e.metric("Rejected", rejected_count)
    f.metric("Duplicate attempts", len(dup))

    # Recent invoices
    st.subheader("Recent invoices")

    if df.empty:
        st.info("No invoices saved yet.")
    else:
        display_columns = [
            "id", "vendor", "invoice_number", "invoice_date",
            "total", "verification_status", "approval_status",
            "uploaded_at"
        ]

        available_columns = [
            col for col in display_columns if col in df.columns
        ]

        st.dataframe(
            df[available_columns],
            use_container_width=True,
            hide_index=True
        )

# ============================================================
# INVOICE HISTORY
# ============================================================
# ============================================================
# INVOICE HISTORY
# ============================================================
elif page == "Invoice History":
    st.header("📚 Invoice History")

    df = load_table("SELECT * FROM invoices ORDER BY id DESC")

    if df.empty:
        st.info("No invoice records found.")

    else:
        display_columns = [
            "id",
            "vendor",
            "invoice_number",
            "invoice_date",
            "due_date",
            "subtotal",
            "tax",
            "total",
            "verification_status",
            "approval_status",
            "source_filename",
            "uploaded_at"
        ]

        # Safely display only existing database columns
        available_columns = [
            column for column in display_columns
            if column in df.columns
        ]

        st.dataframe(
            df[available_columns],
            use_container_width=True,
            hide_index=True
        )

# ============================================================
# HUMAN REVIEW
# ============================================================
# ============================================================
# HUMAN REVIEW
# ============================================================
elif page == "Human Review":
    st.header("👤 Human review and approval")

    df = load_table("""
        SELECT * FROM invoices
        WHERE approval_status = 'Pending Review'
        ORDER BY id DESC
    """)

    if df.empty:
        st.info("No invoices are waiting for review.")
        st.write("Upload a new invoice and save it as Pending Review.")
    else:
        for _, row in df.iterrows():

            invoice_id = int(row["id"])

            title = (
                f"#{invoice_id} — {row['vendor']} "
                f"— {row['invoice_number']}"
            )

            with st.expander(title, expanded=True):

                st.write(f"**Invoice date:** {row['invoice_date']}")
                st.write(f"**Due date:** {row['due_date'] or 'Not provided'}")
                st.write(f"**Subtotal:** ₹{float(row['subtotal'] or 0):,.2f}")
                st.write(f"**Tax:** ₹{float(row['tax'] or 0):,.2f}")
                st.write(f"**Total:** ₹{float(row['total'] or 0):,.2f}")

                st.write(
                    f"**Verification:** {row['verification_status']}"
                )

                try:
                    line_items = json.loads(
                        row["line_items_json"] or "[]"
                    )
                except Exception:
                    line_items = []

                if line_items:
                    st.dataframe(
                        pd.DataFrame(line_items),
                        use_container_width=True,
                        hide_index=True
                    )

                notes = st.text_area(
                    "Reviewer notes",
                    value=row["review_notes"] or "",
                    key=f"notes_{invoice_id}"
                )

                # SAVE NOTES
                if st.button(
                    "💾 Save Notes",
                    key=f"save_notes_{invoice_id}"
                ):
                    update_review(
                        invoice_id,
                        "Pending Review",
                        notes
                    )
                    st.success("Review notes saved successfully.")
                    st.rerun()

                if row["verification_status"] != "Verified":
                    st.warning(
                        "Automated checks are pending. "
                        "Approval is disabled until the invoice "
                        "passes verification."
                    )

                col1, col2 = st.columns(2)

                # APPROVE
                with col1:
                    if st.button(
                        "✅ Approve",
                        key=f"approve_{invoice_id}",
                        disabled=(
                            row["verification_status"] != "Verified"
                        )
                    ):
                        update_review(
                            invoice_id,
                            "Approved",
                            notes
                        )
                        st.success("Invoice approved successfully.")
                        st.rerun()

                # REJECT
                with col2:
                    if st.button(
                        "❌ Reject",
                        key=f"reject_{invoice_id}"
                    ):
                        update_review(
                            invoice_id,
                            "Rejected",
                            notes
                        )
                        st.warning("Invoice rejected.")
                        st.rerun()


# ============================================================
# DUPLICATE ATTEMPTS
# ============================================================
elif page == "Duplicate Attempts":
    st.header("🔁 Duplicate attempts")
    df = load_table("SELECT * FROM duplicate_attempts ORDER BY id DESC")
    if df.empty:
        st.info("No duplicate attempts recorded.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇️ Download duplicate attempts CSV",
            df.to_csv(index=False).encode("utf-8"),
            "duplicate_attempts.csv", "text/csv"
        )


# ============================================================
# FOOTER
# ============================================================
st.divider()
st.caption(
    "Invoice Reader AI • Early-career challenge demo • "
    "PDF text extraction + optional OCR + rule-based validation + human review. "
    "Not an accounting system, fraud detector, or payment processor."
)
