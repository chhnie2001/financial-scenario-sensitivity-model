## Sample Outputs

### Revenue Scenario Projection
![Revenue Scenario](outputs/revenue_scenario.png)

### Gross Profit Sensitivity Heatmap
![Heatmap](outputs/gross_profit_heatmap.png)

### Operating Break-even Analysis
![Break-even](outputs/break_even_analysis.png)

# Financial Scenario & Sensitivity Modeling

A Python-based financial modeling project that analyzes historical financial performance and simulates forward-looking scenarios using sensitivity analysis and break-even evaluation.

This project demonstrates how financial analysts can combine structured financial data, scenario modeling, and Python-based analytics to support decision-making.

---

# Project Overview

This project builds a simple financial modeling pipeline using historical financial data from **Applied Optoelectronics, Inc. (AAOI)**.

The workflow includes:

• Historical financial data preparation  
• Revenue and cost projection modeling  
• Scenario analysis under different growth assumptions  
• Sensitivity analysis across key variables  
• Break-even evaluation  
• Data visualization and summary outputs  

The goal is to demonstrate **financial modeling, analytical thinking, and Python-based decision support workflows**.

---

# Key Features

### Financial Scenario Modeling

Revenue and cost projections are simulated using parameterized assumptions such as:

- revenue growth rate
- cost structure
- operating margin

The model generates projected financial outcomes under multiple scenarios.

---

### Sensitivity Analysis

The project evaluates how financial outcomes respond to changes in key variables, including:

- revenue growth
- cost structure
- operating leverage

Sensitivity tables help identify the most influential drivers of profitability.

---

### Break-even Analysis

Operating break-even is the revenue required for gross profit to cover operating expenses. It is not net-income break-even and excludes financing costs, taxes, and other non-operating effects.

---

### Data Visualization

The model generates visual outputs such as:

- revenue projections
- profit sensitivity heatmaps
- break-even charts

These help communicate financial insights clearly.

---

# Project Structure


financial-scenario-sensitivity-model

data/
aaoi_financials.csv
fetch_aaoi_financials.py

model/
projection_model.py

notebooks/
scenario_model.ipynb

outputs/
revenue_scenario.png
gross_profit_heatmap.png
break_even_analysis.png
scenario_summary.csv
scenario_summary_with_breakeven.csv

README.md
requirements.txt


---

# Data Source

The checked-in AAOI snapshot covers FY2013–FY2025 and uses [SEC EDGAR Company Facts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001158114.json) as of February 26, 2026, the filing date of the [FY2025 10-K](https://www.sec.gov/Archives/edgar/data/1158114/000143774926005875/aaoi20251231_10k.htm). USD amounts are in millions; gross margin is a percentage. As audit anchors, the [FY2020 10-K](https://www.sec.gov/Archives/edgar/data/1158114/000143774921004108/aaoi20201231_10k.htm) reports $234.623M annual revenue and the FY2025 10-K reports $191.515M operating expenses.

The refresh requires full-calendar-year USD observations in 10-K/10-K/A filings and keys each row by the observation's dates, not filing fiscal year. It selects the latest qualifying filing through the cutoff (preferring the current revenue tag on ties), prints source accessions and refuses to replace the snapshot if any requested metric is missing or the selection is ambiguous.

---

# Modeling Logic

The FY2026 scenarios are an illustration anchored to the FY2025 10-K, not a current forecast.

- Projected revenue = FY2025 revenue × (1 + scenario revenue growth).
- Gross profit = projected revenue × scenario gross margin; cost of goods sold = revenue − gross profit.
- Operating break-even revenue = FY2025 reported operating expenses ÷ scenario gross margin. This assumes operating expenses remain fixed at their FY2025 level.
- Break-even gap = projected revenue − operating break-even revenue.

Under 20% revenue growth and 34% gross margin, the upside case projects $546.858M in sales, about $16.421M below the $563.279M operating break-even threshold.

---

# Example Outputs

The project produces several analytical outputs.

### Revenue Projection

Revenue scenarios under different growth assumptions.

### Profit Sensitivity

Heatmap illustrating how profitability changes with revenue growth and cost structure.

### Break-even Analysis

Revenue level required to achieve positive operating profit.

---

# How to Run

### Install dependencies


pip install -r requirements.txt


### Refresh financial data (optional)

The included snapshot works offline. To reproduce it from EDGAR, supply your own application and contact email in the SEC request header:

```sh
python data/fetch_aaoi_financials.py --user-agent "AAOI financial scenario model you@example.com"
```

The default cutoff is February 26, 2026. Use `--companyfacts-json` with a saved response for an offline refresh. To explore a new vintage without overwriting the published one, use `--as-of`, `--through-year`, and a separate `--output` path.

### Run the model

Open the notebook:


notebooks/scenario_model.ipynb


Restart the kernel and run all cells to generate analysis outputs. Use a local UTF-8 CSV file (BOM optional). The notebook rejects duplicate named headers and NUL characters, and checks that every nonblank record has exactly as many fields as the header. An extra field can otherwise shift the year into an implicit index and put the wrong amounts in the baseline. Quote notes containing commas or line breaks. For a blank final optional field, keep the trailing comma; if a record has the wrong width, the error gives its ending line number and the expected and actual field counts.

The model checks that the snapshot contains one row per fiscal year, includes FY2025, and has finite numeric financial inputs, positive revenue, and nonnegative operating expenses. If validation fails, correct the input before rerunning; existing output files are not refreshed. This checks input consistency, not the authenticity of manually edited values.

Edit the scenario assumptions as decimals (for example, `0.34` for a 34% margin). The model rejects nonfinite inputs/results, growth below −100%, and margins above 100% before writing the reports. A zero or negative margin is allowed but has no reported operating break-even threshold or gap. The one-dimensional growth sweep uses the Base scenario’s margin; the heatmap keeps its own independent margin grid.

Run offline regression tests from the repository root with `python -m unittest discover -s tests -v`.

---

# Skills Demonstrated

This project demonstrates the following capabilities:

- Financial modeling
- Scenario analysis
- Sensitivity analysis
- Business analytics
- Python data analysis
- Data visualization
- Structured analytical workflows

---

# Potential Extensions

Future improvements could include:

- discounted cash flow modeling
- Monte Carlo simulation
- multi-company peer comparison
- automated financial statement parsing

---

# Author

Chu Haonie  
MS Business Analytics – Washington University in St. Louis