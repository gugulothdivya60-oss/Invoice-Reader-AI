# Invoice Reader AI – Questions & Assumptions

# 1. Assumptions

1. Uploaded invoices are assumed to be in PDF format.
2. Invoice information is extracted from the available PDF text.
3. The application uses rule-based checks to verify invoice calculations.
4. Duplicate invoices are identified using invoice details and PDF file hashing.
5. Invoices requiring additional checking are sent for human review.
6. Human approval is required before considering an invoice approved.
7. The application is a demonstration tool and does not initiate payments.

# 2. Questions for Further Development

1. Should the application support scanned invoices through OCR?
2. Should multiple invoice formats and languages be supported?
3. Should users have different roles, such as Clerk and Administrator?
4. Should approved invoices be exportable as Excel or PDF reports?
5. Should the system maintain a complete audit history of review decisions?

# 3. Limitations

- Text extraction depends on the PDF content and format.
- Scanned PDF OCR support is not currently implemented.
- Rule-based verification cannot guarantee that an invoice is genuine.
- Human review is necessary for uncertain or suspicious records.

# 4. Future Improvements

- Add OCR support for scanned invoices.
- Improve extraction for different invoice layouts.
- Add audit logs and reporting.
- Improve user access and approval management.

# Conclusion

This document records the assumptions, open questions, limitations, and possible improvements identified during the development of Invoice Reader AI.
