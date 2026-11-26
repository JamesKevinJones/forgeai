# How the demo documents were made

Both demo corpora are synthetic. They were written by an LLM (Claude Opus 5.5) from the
prompt below, then rendered to PDF/CSV by `demos/make_docs.py`. The source text lives in
`demos/_synthesis/` so every number in the PDFs can be traced. The company names
(Northwind Maritime, Harbourline Marine Supplies, Baltic Spares GmbH) are fictional.

## Prompt used

> You are writing realistic internal documents for a fictional Indian ship-management
> company, "Northwind Maritime Pvt Ltd", with shore offices in Mumbai and Chennai.
>
> **Set A, HR (three policy documents, ~500-800 words each):**
> 1. Leave Policy: annual, sick, maternity/paternity, bereavement, carry-over, how to apply.
> 2. Travel and Expense Policy: travel classes, per diems by city tier, hotel caps,
>    claim deadlines, receipts, mileage, approvals.
> 3. Remote Work and Code of Conduct: hybrid rules, core hours, equipment allowance,
>    gifts, conflicts of interest, whistleblowing, disciplinary steps.
>
> Use concrete numbers (days, rupee amounts, deadlines) so questions have checkable answers.
> Deliberately leave OUT: salary credit dates, payroll, income-tax declarations, and
> individual employee cases, so a groundability check has real gaps to find.
>
> **Set B, ship-spares procurement:**
> 1. A spares catalogue CSV, ~40 rows: part_no, description, equipment, maker, unit,
>    unit_price_usd, supplier_id, stock_status, lead_time_days, min_order_qty.
> 2. Supplier terms for two approved suppliers (one Singapore, one Hamburg): payment terms,
>    Incoterms, minimum order value, urgent-delivery surcharge, warranty, returns.
> 3. A purchasing procedure: approval thresholds, quotation rules, emergency procurement.
>
> Keep facts consistent across documents (supplier IDs in the CSV must match the terms
> documents). Do not include real people, phone numbers or email addresses.
