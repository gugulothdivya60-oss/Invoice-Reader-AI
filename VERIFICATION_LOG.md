# Invoice Reader AI – Verification Log

1. Testing Overview

The application was tested using sample invoice PDFs to verify invoice extraction, calculation checks, duplicate detection, and human review functionality.

2. Test Results

### TC-01: Valid Invoice
- Expected: Invoice details extracted correctly.
- Actual: Subtotal ₹3,800, Tax ₹684, Total ₹4,484.
- Status: Passed.

### TC-02: Duplicate Invoice
- Expected: Duplicate invoice detected.
- Actual: Existing vendor and invoice number detected.
- Status: Passed.

### TC-03: Same PDF Uploaded Again
- Expected: Duplicate PDF detected.
- Actual: Duplicate PDF upload prevented.
- Status: Passed.

### TC-04: Human Review
- Expected: Invoice displayed for manual checking.
- Actual: Invoice appeared in Human Review section.
- Status: Passed.

### TC-05: Pending Review
- Expected: Invoice saved with Pending Review status.
- Actual: Pending Review workflow tested.
- Status: Passed.

### TC-06: Review Rejection
- Expected: Rejected invoice removed from pending list.
- Actual: Invoice no longer appeared in pending review list.
- Status: Passed.
3. Issues Identified During Testing

1. Duplicate invoice attempts initially displayed a message that the invoice was not saved.
2. Uploading the same PDF again triggered duplicate detection even when the extracted invoice number was changed.
3. Human review records needed to be checked after saving and refreshing the application.
4. The review list displayed "No invoices are waiting for review" after the invoice was rejected.

4. Corrections and Improvements

- Improved duplicate detection using invoice details and PDF file hashing.
- Added human review functionality.
- Added pending review status.
- Improved invoice record handling and database operations.
- Added duplicate prevention to avoid repeated invoice records.

5. Sample Invoice Used

Vendor: Green Leaf Office Supplies (Fictional)

Invoice Number: GL-2026-1042

Invoice Date: 18-Dec-2026

Subtotal: ₹3,800

Tax: ₹684

Total: ₹4,484

6. Conclusion

The application successfully demonstrated invoice data extraction, rule-based verification, duplicate detection, and human review workflows using sample invoice PDFs.

The application does not guarantee invoice authenticity or initiate payments.