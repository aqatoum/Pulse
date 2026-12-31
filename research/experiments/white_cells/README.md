# White-cell early warning on real data
- `weekly_*.csv` (except `weekly_lippe.csv`): weekly totals we computed from Zenodo 21876478 (doi.org/10.5281/zenodo.21876478, CC BY 4.0). No person-level data.
- `weekly_lippe.csv`: Klinikum Lippe, Germany, Zenodo 15674541 (doi.org/10.5281/zenodo.15674541, CC BY 4.0); weekly totals made by us, dates moved by the source, so use week numbers only. See METHODS 15.1.
- `flunet_china_weekly.csv`: World Health Organization, FluNet, China, 2024–2025, accessed 2026-12-31. All sources added per week. WHO does not endorse this project.
- `results.json`: made by `scripts/run_white_cells.py evaluate`. Rules: `docs/PROTOCOL_WHITE_CELLS.md`.
