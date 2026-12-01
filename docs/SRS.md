# Software Requirements Specification

## Member 1 contribution: project management, integration and dashboard

The JPMS dashboard shall display:

- total medicine records;
- total quantity across medicine stock;
- low-stock medicine count;
- out-of-stock medicine count;
- expired medicine count;
- medicines expiring within 30 days;
- total sales for the current calendar day.

The dashboard shall be protected by the shared Flask session. Unauthenticated requests shall redirect to login. All displayed values shall be queried from the shared SQLite database. Database and rendering failures shall be logged and returned as controlled error responses.

The dashboard links to shared medicine, stock, supplier and sales areas owned by other team members. It does not replace or create competing implementations for those modules.
