# Questions & Assumptions

## Questions already sent
1. Should the system support only PDF invoices, or scanned images too?
2. Should duplicates be identified by invoice number only, or vendor + invoice number?
3. Should multiple currencies be supported?
4. What should happen when extracted details are incomplete?
5. Should a human approve every invoice before payment?

## More questions for the council
- Which invoice layouts and languages are common?
- Which fields are mandatory?
- How should credit notes and amended invoices be handled?
- What rounding tolerance is acceptable?
- What roles and permissions are required?
- What are the retention, privacy, and audit requirements?

## Assumptions
- PDF upload is the input format; OCR is optional for scanned PDFs.
- Amounts are treated as INR in this demo.
- Duplicate checks use file hash and vendor + invoice number.
- Incomplete or inconsistent data requires human review.
- The app does not initiate payments.
- SQLite is used only for a local demonstration.
