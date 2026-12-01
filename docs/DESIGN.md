# System Design

## Dashboard architecture

The dashboard uses `routes/dashboard.py` as a Flask blueprint. `database.py` provides the shared request-scoped SQLite connection and creates the agreed base tables. `app.py` creates the application, initializes one database, handles authentication entry points, and registers the blueprint.

## Data contract

The dashboard reads `medicines`, `stock_batches`, and `sales`.
Low stock means non-expired available quantity is greater than zero but below
`minimum_stock`. Out of stock means available quantity is zero or below.
Expired means a batch expiry date earlier than today. Near expiry means a batch
expiry date from today through 30 days after today.

Chart.js receives serialized lists generated from database queries. Bootstrap 5 provides responsive layout, with project styles in `static/css/dashboard.css` and chart behavior in `static/js/dashboard.js`.
