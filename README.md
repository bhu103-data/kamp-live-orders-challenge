# KAMP live orders | Three hours of craft sales

The stream generated **$42,130.45 in GMV** from **1,801 completed orders**. The strongest ten minutes were **20:30–20:40** with $3,219.55 across 152 orders and 211 units. The Watercolor Pan Kit earned 28.8% of all GMV.

[All 18 time blocks](outputs/sales_10min_blocks.csv) · [All 8 products](outputs/top_products.csv) · [Totals and audit](outputs/summary.json)

![GMV by ten-minute block, top three products and final-hour change](outputs/kamp_live_dashboard.png)

## Top three by GMV

| Rank | Product | Orders | Units | GMV |
| ---: | --- | ---: | ---: | ---: |
| 1 | P101 · Watercolor Pan Kit | 312 | 440 | $12,142.20 |
| 2 | P100 · Glitter Gel Pen Set (24 ct) | 375 | 533 | $6,299.40 |
| 3 | P103 · Mini Easel Bundle | 127 | 187 | $6,286.60 |

The pen set led on volume. It took 533 pen sets to earn just **$12.80** more than 187 easel bundles.

## A test for the host

Bring the Watercolor Pan Kit back for a short demo at **21:10**. Show how to use it with the Mini Easel Bundle. On a comparable stream, try the same slot without the demo and compare 21:10–21:30 GMV and average order value. Keep discounts the same so the comparison is easier to interpret.

Why that slot? GMV fell **26.5%** from $16,051.75 in the second hour to $11,794.90 in the third. The weakest block after the peak started at 21:20 ($1,486.60). The kit alone fell from $4,421.20 to $3,087.00 between those hours.

Discounts are worth testing separately. From 20:30 to 20:50, 55 of 62 Paint Marker 12 Pack orders had a discount. Comparing those two blocks with the other 16, marker GMV rose from $177.65 to $582.40 per block on average. That accounts for **44.3%** of the increase in average block GMV. The other products together accounted for the rest. The export has no viewer counts or host activity, so it cannot establish what caused the spike.

## How the numbers were built

The [KAMP brief](https://agencykamp.com/careers/challenge/brief) defines GMV as sales after discounts. Each unique order in this sample is one product line. I count completed orders and use `quantity × unit price − line discount`. Discounts scale with the quantity on multi-unit rows, so each line discount comes off once. Gross sales of $43,023.00 less $892.55 in discounts give $42,130.45. Dividing by completed orders gives **$23.39** per order.

| Decision | Reason and effect |
| --- | --- |
| Remove the test and exact duplicate | Of 2,002 rows, KO-TEST1 is a $12 test marked completed. KO-10301 repeats an identical refund. Removing these two rows leaves 2,000 distinct orders. Conflicting copies would stop the script. |
| Exclude 111 cancellations and 88 refunds | Their discounted values are $2,519.90 and $2,582.60. Neither status represents a retained sale. Subtracting refunds again would double count them. |
| Normalize price and status | Read the dollar sign in KO-10700 as currency formatting. Trim spaces and lowercase the status on KO-10900 so it counts as completed. |
| Estimate one missing quantity | KO-11100 has no quantity. One unit is the most common observed quantity for P105 (210 of 304 other orders). Excluding the row instead would lower GMV by $6 to $42,124.45 and leave the top three unchanged. |
| Use the export's UTC−05:00 offset | KO-11300 has only a local date and time. Adjacent IDs show 20:47:00 and 20:47:13 at UTC−05:00, supporting a 20:47 interpretation. This is an inference. Moving the order one hour later would move $6 between blocks without changing total GMV. |

The 18 blocks cover 19:00 up to 22:00 on November 14, 2026. Each includes its start and excludes its end. Money uses decimal arithmetic. The script checks orders, units, gross sales, discounts and GMV against both the time and product totals before writing the report.

## Reproduce the report

Use Python 3.11 or later. Download the [synthetic order export](https://agencykamp.com/careers/challenge/kamp-live-orders-sample.csv) to `data/kamp-live-orders-sample.csv`. The repository includes only aggregate outputs.

```sh
python -m pip install -r requirements.txt
python analyze.py
```

To compare a fresh run with the checked-in files, run `python analyze.py --out review`. The script also accepts a CSV path as its first argument. Fonts can vary across operating systems.

## How I used AI

I wrote prompts that explained the challenge and flagged fields, unusual characters and formatting that a model might misread. I asked different models to start from the original CSV and compared their methods and results. AI wrote the Python code, generated the dashboard and drafted this README.
