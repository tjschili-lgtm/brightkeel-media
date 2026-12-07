# Data dictionary
| field | type | notes |
|---|---|---|
| change_id | text | unique across file (trim + case-insensitive) |
| job_id | text | free text, any value |
| approval_status | text | `approved` counts; anything else is excluded |
| approved_at | ISO 8601 with timezone | e.g. 2026-12-01T09:00:00Z or 2026-12-02T09:00:00-08:00 |
| currency | 3-letter code | must equal --currency |
| price | number >= 0, <= 100,000,000 | revenue for the change |
| material_cost | number >= 0 | |
| labor_hours | number >= 0, <= 1,000,000 | |
| labor_rate | number >= 0 | per hour |
| subcontract_cost | number >= 0 | |
| other_cost | number >= 0 | |
