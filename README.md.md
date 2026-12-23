# Invoice Reader AI

A Streamlit application for extracting key information from supplier invoice PDFs, checking basic calculations, detecting duplicate submissions, and supporting a human review workflow.

## Overview

Invoice Reader AI brings common first-stage invoice checks into one interface. A user uploads a PDF, reviews the extracted information, checks validation results, and can send the invoice for human approval.

This application is a review assistant. It does not prove that an invoice is genuine and does not initiate or release payments.

## Key Features

- Upload supplier invoice PDFs and extract available text.
- Identify vendor, invoice number, dates, line items, quantities, prices, and totals where present.
- Check line-item amounts and compare subtotal, tax, and total values.
- Check for previously submitted invoices to help prevent duplicate records.
- Save invoices for human review, add review notes, and record approval or rejection.
- Store invoice records and review status in a local SQLite database.

## Technology

- Python — application logic and data processing
- Streamlit — user interface
- SQLite — local data storage
- pandas — tabular data handling
- pypdf — PDF text extraction
- PyMuPDF / fitz — PDF handling support, where used
- pytesseract and Pillow — OCR-related Python dependencies; OCR also requires the separate Tesseract engine

## Run the Application

Open Command Prompt in the project folder and run:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local address shown in the terminal.

## Typical Workflow

1. Upload a supplier invoice PDF.
2. Review the extracted vendor, invoice, date, item, and amount fields.
3. Check calculation and validation results.
4. Check whether the invoice appears to be a duplicate.
5. Save it as **Pending Review** if a person needs to check it.
6. Add review notes and record an approval or rejection decision.

## Project Files

- `app.py` — main Streamlit application
- `requirements.txt` — Python package dependencies
- `README.md` — project overview and run instructions
- `questions` — challenge questions or working notes
- `assumptions` — assumptions made during development and testing
- `invoices.db` — local SQLite database created by the application, if present

## Notes and Limitations

- Extraction quality depends on the structure and readability of the PDF.
- Scanned or image-only PDFs may need OCR. The pytesseract package alone is not enough; the separate Tesseract OCR engine must be installed and configured.
- Rule-based checks can flag inconsistencies, but cannot confirm that a supplier, invoice, or transaction is legitimate.
- Human approval records a review decision only; the application does not make payments.
- Use fictional or authorised sample documents for testing. Do not publish confidential invoices, database files, credentials, or personal information in a public repository.

## Possible Future Improvements

Support for more invoice layouts, a complete OCR setup, clearer field-level confidence indicators, and exportable review reports.
