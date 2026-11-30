# 🛒 Blinkit Grocery Sales & Marketing Analytics Dashboard

> **Project Status:** Completed (January 22, 2025) | **Maintainer:** R Vikram

## 1. Project Title & Overview
**Blinkit Grocery Sales & Marketing Analytics** is an end-to-end quick commerce analytics solution delivering 360° visibility into commercial performance, fulfillment logistics, customer sentiment, and marketing acquisition efficiency. The project analyzes ₹4.97M in gross revenue across 5,000 orders using an 8-table relational Star Schema modeled in Power BI.

---

## 2. Business Problem
In the hyper-competitive quick commerce sector (10–15 minute delivery promises), profitability hinges on tight unit economics, route-level delivery punctuality, and marketing capital allocation. Blinkit decision-makers required answers to four strategic questions:
1. Where are order fulfillment delays occurring, and how severely do delivery delays depress customer satisfaction (CSAT)?
2. Which grocery categories generate sustainable gross margins versus high warehouse spoilage/damage rates?
3. What is the true return on advertising spend (ROAS) across paid marketing channels?
4. How can dark stores balance inventory stock levels against constrained product shelf-lives?

---

## 3. Project Objectives
* Design and implement an 8-table relational Star Schema model optimized for rapid DAX aggregation.
* Standardize dirty timestamps, fill null delivery delay reasons, and clean whitespace using Python (Pandas).
* Validate key commercial KPIs using pure SQL queries (`blinkit_queries.sql`).
* Build a 4-page executive Power BI dashboard with a custom dark-mode neon green palette.
* Provide actionable merchandising, logistics, and paid media recommendations.

---

## 4. Dataset Description
* **Source:** [Kaggle - Blinkit Sales Dataset](https://www.kaggle.com/datasets/akxiit/blinkit-sales-dataset)
* **Tables:** 8 Normalized CSV Files (`Customers`, `Orders`, `OrderItems`, `Products`, `Delivery`, `Feedback`, `Marketing`, `Inventory`) + 2 Excel Icon Lookup Tables.
* **Total Records:** 103,341 rows across all operational entities (75,173 Inventory, 5,400 Marketing, 5,000 Orders, 5,000 OrderItems, 5,000 Delivery, 5,000 Feedback, 2,500 Customers, 268 Products).
* **Timeframe:** Multi-month operational log across dark store fulfillment hubs.

---

## 5. Tools & Technologies
* **Power BI Desktop:** Multi-page dashboard, Star Schema relationship modeling, custom theme JSON.
* **DAX:** 9 documented measures (`DIVIDE`, `CALCULATE`, `COUNTROWS`, `DISTINCTCOUNT`, `AVERAGE`, `SUM`) — see [Documentation/DAX_Measures.md](Documentation/DAX_Measures.md).
* **Python 3.12 (Pandas, Pillow):** Multi-table data cleaning pipeline and custom 1080p canvas background generation.
* **SQL (MySQL 8.0):** Relational schema DDL with foreign keys and indexes, KPI validation queries, and channel attribution logic.
* **Excel:** Category and rating visual iconography lookup tables.

---

## 6. Data Architecture (Star Schema & Pipeline)

```mermaid
flowchart LR
    A["Raw 8 CSVs\n(103,341 rows)"] --> B["Python ETL\n(process_blinkit_data.py)"]
    B --> C["MySQL 8.0 Schema\n(blinkit_queries.sql)"]
    B --> D["Power BI Star Schema\n(Blinkit Sales Analytics.pbix)"]
    E["Canvas Generator\n(generate_blinkit_bg.py)"] --> D
```

```
                          ┌────────────────────────┐
                          │       Customers        │
                          └───────────┬────────────┘
                                      │ 1
                                      │
                                      │ N
┌─────────────────┐ 1             N ┌─┴──────────────────────┐ 1             N ┌─────────────────┐
│    Products     ├─────────────────┤        Orders          ├─────────────────┤    Delivery     │
└────────┬────────┘                 └─┬──────────────────────┘                 └─────────────────┘
         │ 1                          │ 1
         │                            │
         │ N                          │ N
┌────────┴────────┐                 ┌─┴──────────────────────┐
│   OrderItems    │                 │       Feedback         │
└─────────────────┘                 └────────────────────────┘
```
`Marketing` and `Inventory` are standalone tables in the model: Marketing is
analyzed by campaign/channel/date, and Inventory by product/date — neither
joins directly to Orders.

---

## 7. Data Cleaning Methodology
Data processing is automated via [process_blinkit_data.py](process_blinkit_data.py):
1. **String Normalization:** Stripped carriage returns (`\r`), newlines (`\n`), and extraneous whitespace from all text attributes.
2. **Date Standardization:** Converted heterogeneous date formats (`DD-MM-YYYY` and `YYYY-MM-DD HH:MM:SS`) to standard ISO timestamps; values that cannot be parsed are counted in the run summary instead of failing silently.
3. **Missing Value Imputation:** Imputed missing values in `reasons_if_delayed` with `'On Time'` to prevent reporting biases.
4. **Duplicate Removal:** Exact duplicate rows are dropped and the count is reported per file.
5. **Schema Validation:** Each raw file is checked against its expected columns before any transformation runs, so a renamed or missing column fails fast with a clear error.
6. **Relational Integrity:** After processing, the pipeline reports orphan order items, orders referencing unknown customers, and order items referencing unknown products.

---

## 8. SQL Analysis
The project includes a production-grade SQL script in [blinkit_queries.sql](blinkit_queries.sql) containing:
* Database DDL table definitions with primary keys, foreign key constraints, and indexes on join/filter columns.
* KPI validation queries (Gross Revenue, AOV, Delivery Punctuality Rate).
* Category profitability rankings and warehouse damage rates (divide-by-zero guarded with `NULLIF`).
* Marketing channel ROAS calculations and sentiment distribution (via a CTE, scanned once).

---

## 9. Python Implementation
* **[process_blinkit_data.py](process_blinkit_data.py):** Automated multi-table ETL pipeline. Run `python process_blinkit_data.py --help` for the `--input-dir` / `--output-dir` options.
* **[generate_blinkit_bg.py](generate_blinkit_bg.py):** Generates 1920x1080 dark charcoal canvas with Blinkit neon green divider accents (`--output`, `--width`, `--height`, `--sidebar-width` options).

---

## 10. Power BI Dashboard
The dashboard [Blinkit Sales Analytics.pbix](Blinkit%20Sales%20Analytics.pbix) comprises four dedicated analytical views:
1. **Business Overview:** Top-level revenue KPIs, monthly order trajectory, payment mix, and delivery status breakdown.
2. **Product Analysis:** Category revenue breakdown, top brands treemap, and profit margin vs sales volume matrix.
3. **Delivery & Feedback:** On-time fulfillment %, delay driver analysis, CSAT by customer segment, and review categories.
4. **Revenue & Marketing:** Channel spend vs attributed revenue, campaign ROAS comparison, and impression-to-conversion funnel.

```text
+-------------------------------------------------------------------------+
| [BLINKIT]  EXECUTIVE ANALYTICS DASHBOARD        [Date] [City] [Segment] |
+------------+------------------------------------------------------------+
|  Nav Rail  |  [Rev: ₹4.97M]  [Orders: 5,000]  [AOV: ₹994]  [OnTime: 69%] |
|  --------  +------------------------------------------------------------+
|  Overview  |  Monthly Revenue Trend (Line)   |  Category Margin (Bar)   |
|  Products  |  ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~  |  [|||||||||  ] Snacks    |
|  Delivery  |  / \    /\      /\              |  [|||||||    ] Dairy     |
|  Marketing | /   \__/  \____/  \___          |  [|||||      ] Bakery    |
|            +------------------------------------------------------------+
|  [Theme]   |  On-Time vs Late CSAT (4.45 vs 1.85) | Channel ROAS (1.97x)|
+------------+------------------------------------------------------------+
```

---

## 11. Dashboard Screenshots
Dashboard preview assets are located in the [Screenshots/](Screenshots/) directory:

![Dashboard Theme Preview](Screenshots/01_dashboard_canvas_theme.png)

*The complete interactive dashboard can be explored via [Blinkit Sales Analytics.pbix](Blinkit%20Sales%20Analytics.pbix).*

---

## 12. Key Performance Indicators (KPIs)
| KPI | Value | Business Significance |
|:---|:---:|:---|
| **Total Revenue** | ₹4.97M | Gross merchandise sales volume |
| **Total Orders** | 5,000 | Total customer fulfillment cycles |
| **Total Customers** | 2,500 | Unique transacting user base |
| **Average Order Value (AOV)** | ₹994.48 | Mean basket expenditure |
| **On-Time Delivery %** | 69.40% | Quick-commerce 15-minute SLA fulfillment |
| **Average CSAT Rating** | 3.34 ⭐ | Customer feedback score out of 5 stars |
| **Average Gross Margin** | 27.78% | Catalog profitability margin |
| **Marketing Campaign ROAS** | 1.97x | Revenue return per advertising rupee |

---

## 13. Business Insights
*Detailed insights available in [Documentation/Blinkit_Analytics_Insights.md](Documentation/Blinkit_Analytics_Insights.md).*
* **SLA Delay Penalty:** On-time deliveries average **4.45 ⭐**, while late deliveries crash to **1.85 ⭐**, driving overall CSAT down to 3.34.
* **Peak Bottlenecks:** 42% of late deliveries occur during the 7 PM – 10 PM dinner rush due to temporary rider shortages.
* **Marketing Efficiency:** Google Search Ads deliver 2.45x ROAS (high-intent), whereas Meta Social Ads achieve 1.65x ROAS (awareness).

---

## 14. Strategic Recommendations
1. **Peak Dynamic Surcharging:** Introduce dynamic delivery fee surcharges during dinner rush and heavy rainfall to subsidize extra rider incentives.
2. **High-Margin Bundles:** Bundle low-margin perishables (Dairy) with high-margin items (Personal Care/Snacks) to lift AOV beyond ₹1,200.
3. **Inventory Reorder Automation:** Implement automated safety stock triggers for Dairy & Bakery SKUs with under 3 days of shelf life.

---

## 15. Project Folder Structure
```
Blinkit-Grocery-Analytics/
│
├── Blinkit Sales Analytics.pbix         # Interactive Power BI report
├── Blinkit_Theme.json                   # Custom visual palette theme
├── Blinkit_Background.png               # High-res canvas background
├── blinkit_queries.sql                  # SQL schema, KPI + analysis queries
├── process_blinkit_data.py              # Automated data cleaning pipeline
├── generate_blinkit_bg.py               # Background generation script
├── requirements.txt                     # Pinned Python dependencies
├── LICENSE                              # MIT license
├── .github/workflows/ci.yml             # Compile + test workflow
├── tests/                               # unittest suite (tiny fixtures)
│   ├── test_etl.py                      # ETL cleaning/validation tests
│   └── test_sql.py                      # Static SQL structure checks
├── Customers.csv                        # Cleaned Customers entity
├── Orders.csv                           # Cleaned Orders fact table
├── OrderItems.csv                       # Order line item junction table
├── Products.csv                         # Products dimension table
├── Delivery.csv                         # Delivery performance table
├── Feedback.csv                         # Customer reviews & CSAT ratings
├── Marketing.csv                        # Paid campaign performance
├── Inventory.csv                        # Stock levels & damaged units
├── Category_Icons.xlsx                  # Category icon lookup table
├── Rating_Icon.xlsx                     # Rating icon lookup table
├── blinkit_logo.png                     # Brand asset
├── blinkit_delivery_bag.png             # Brand asset
├── Documentation/
│   ├── DAX_Measures.md                  # DAX measure catalog (9 measures)
│   └── Blinkit_Analytics_Insights.md    # Analytical business findings
└── Screenshots/
    └── 01_dashboard_canvas_theme.png    # Dashboard canvas preview
```

---

## 16. Installation Instructions
```bash
# Clone the repository
git clone https://github.com/VIKRAM-1318/Blinkit-Grocery-Analytics.git
cd Blinkit-Grocery-Analytics

# Install required Python dependencies (pinned versions)
pip install -r requirements.txt
```

---

## 17. Execution Instructions
```bash
# Execute data cleaning pipeline (reads raw blinkit_*.csv from the
# current directory, writes cleaned CSVs next to them):
python process_blinkit_data.py

# Keep cleaned output separate from the raw downloads:
python process_blinkit_data.py --input-dir raw --output-dir cleaned

# Regenerate dark-mode canvas background:
python generate_blinkit_bg.py
```

---

## 18. Dataset Download Instructions
Raw files can be re-acquired from [Kaggle - Blinkit Sales Dataset](https://www.kaggle.com/datasets/akxiit/blinkit-sales-dataset). Place the raw CSVs into this folder (or a `raw/` folder) and execute `python process_blinkit_data.py`. Raw `blinkit_*.csv` downloads are git-ignored; only the cleaned CSVs are committed.

---

## 19. Testing
```bash
# Compile-check both scripts
python -m py_compile process_blinkit_data.py generate_blinkit_bg.py

# Run the test suite (tiny fixtures; no real data files needed)
python -m unittest discover -s tests -v
```
The suite covers ETL text/date cleaning, duplicate removal, schema
validation, referential-integrity checks, an end-to-end 8-file pipeline run,
and static checks on `blinkit_queries.sql` (tables, foreign keys, indexes,
`NULLIF` guards). CI runs the same commands on every push
(`.github/workflows/ci.yml`).

---

## 20. Limitations & Future Work
* **Geospatial Route Data:** Dataset lacks live GPS coordinates for route latency optimization.
* **KPI verification:** The KPI values in §12 come from the Power BI model and the DAX catalog; the SQL queries in `blinkit_queries.sql` reproduce them, but they have not been re-run against a live MySQL instance in this environment.
* **Future Work:** Integrate real-time weather and traffic telemetry to dynamically predict delivery SLA times.

---

## 21. Contact & Maintainer
* **Developer & Maintainer:** R Vikram
* **GitHub:** [VIKRAM-1318 (R VIKRAM)](https://github.com/VIKRAM-1318)
* **Email:** `rv367629@gmail.com`
