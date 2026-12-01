# Risk Register

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Shared modules use different table or column names | Dashboard queries fail | Reuse the contract in README.md and agree one migration before integration | Member 1 |
| Team members overwrite each other's files | Lost work | Use feature/dashboard, small commits and pull request review | Member 1 |
| Database is recreated under another path | Dashboard and modules use inconsistent data | Use one `DATABASE` setting from app configuration | Member 1 |
| Authentication contract is incomplete | Dashboard route may be exposed | Require `session["user_id"]` and test protected routes | Member 1 |
| Chart CDN unavailable | Charts may not render | Static layout and database tables remain usable; consider vendoring Chart.js | Member 1 |
