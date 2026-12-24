# The Invoice That Almost Got Paid: Invoice Reader AI

The problem, in my words

The accounts team receives many supplier invoices in PDF format. Manually entering invoice details can lead to mistakes and duplicate payments.

I built Invoice Reader AI to reduce manual work by extracting invoice information, checking basic calculations, identifying possible duplicate submissions, and supporting human review before an approval decision.

The application is designed as an invoice review assistant, not an automatic payment system.

# Questions I asked (and the answers), and questions I'd still ask  

# I submitted these questions to the hiring team:

1. Should the system support only PDF invoices, or scanned images too?
2. How should duplicate invoices be identified: invoice number only, or vendor + invoice number?
3. Should the system support different currencies?
4. What should happen when extracted invoice details are incomplete?
5. Should a human approve every invoice before payment?

The questions were submitted, and the answers were pending at the time of development.

# Additional questions I would ask:

- What invoice formats and languages are commonly received?
- What level of extraction accuracy is required?
- Who can approve or reject an invoice?
- How long should invoice records be retained?

# Assumptions I made

- PDF invoices are the primary input format.
- Vendor name and invoice number together are used for duplicate identification.
- Incomplete or inconsistent information should be reviewed by a human.
- Basic arithmetic checks can help identify possible invoice errors.
- Human approval is recorded in the application.
- The application does not initiate payments.
- SQLite is suitable for this small prototype.

# What I built and how to run it

Invoice Reader AI is a Python application built using Streamlit.

# Main features

- Upload supplier invoice PDFs.
- Extract available invoice text and key information.
- Identify vendor, invoice number, dates, line items, quantities, prices and totals where available.
- Check line-item calculations and invoice totals.
- Identify possible duplicate invoices.
- Save invoice records for human review.
- Add review notes and record approval or rejection decisions.
- Store invoice information using SQLite.

# Technologies used

- Python
- Streamlit
- SQLite
- pandas
- pypdf
- PyMuPDF / fitz, where used
- pytesseract and Pillow for OCR-related support, where configured

# Installation

python -m pip install -r requirements.txt

# Run the application

python -m streamlit run app.py

Open the local URL displayed in the terminal.

# How I checked it works

Testing includes:

- PDF upload and text extraction.
- Checking extracted invoice fields.
- Verifying subtotal, tax and total calculations.
- Checking duplicate invoice submissions.
- Checking human review and approval workflow.
- Checking database record storage.

# Verification log

The following table should be completed with actual test results before submission.
--------------------------------------------------------------------------
Test| Scenario                        |                    Actual result
-------------------------------------------------------------------------
1   |    Standard invoice PDF         |                    [Add result]
2   | Invoice with multiple line items|                    [Add result]
3   | Duplicate invoice submission    |                    [Add result]
4   | Invoice with missing information|                    [Add result]
5   | Messy or scanned invoice        |                    [Add result]
--------------------------------------------------------------------------

For each test, record what the application extracted, any errors, and how the result was checked.

# How I used AI tools

I used ChatGPT as a development assistant during this challenge.

AI assistance included:

- Understanding the challenge requirements.
- Planning application features.
- Developing and improving Python code.
- Debugging application issues.
- Reviewing database and duplicate detection logic.
- Improving documentation and testing plans.

I reviewed and tested the implementation myself. I take responsibility for the code and its behaviour.

AI conversation transcripts will be included with the submission as requested.

# What I'd do next with more time

- Improve OCR support for scanned invoices.
- Support more invoice layouts and formats.
- Add field-level extraction confidence indicators.
- Improve validation and error reporting.
- Add user authentication and role-based approval.
- Provide downloadable verification reports.
- Improve database security and deployment readiness.

# Demo

[https://drive.google.com/file/d/1K-qLmG6RTcKRpNUyds75iQsz_KWb96_H/view?usp=sharing]

# Limitations

- Extraction quality depends on PDF structure and readability.
- Scanned documents require a properly configured OCR engine.
- Rule-based checks cannot prove that an invoice is genuine.
- Human approval is a recorded review decision, not a payment instruction.

This project is a prototype developed for the Associate Developer — Early Careers challenge.
