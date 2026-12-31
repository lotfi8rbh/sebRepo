# Root-cause view (8D step D4): Pump

*All data is fictional.*

**Main finding:** machines from **Plant B, production month 2025-01**
have 89 pump failures per 1,000 machine-months.
All other machines have 2.4, so the batch is **37 times worse**.
The batch is 195 machines (3.9% of all) and causes
43% of all pump failures.

**Test pressure:** the batch has a mean of 8.46 bar, other machines
9.00 bar. 98% of the batch still passed
the end-of-line test (limits 8-10 bar).
Outside the batch, machines below 8.7 bar have a rate of 1.7
(89 machines, 3 failures), compared with 2.4 for all other machines.
So low pressure is a **marker of the bad batch**, but this data does not prove that it is the cause.

**Next steps**
- D3 containment: check stock and installed machines of this batch.
- D4 confirmation: open failed pumps and check the supplier lot. Data shows *where* the problem is, not the physical cause.
- D5/D6: after the corrective action, follow the failure rate of new production months.
- D7: test a tighter pressure limit or a trend alarm on the end-of-line test.

## By plant
| plant | machines | failures | per 1,000 machine-months |
|---|---|---|---|
| Plant A | 1927 | 96 | 2.5 |
| Plant B | 1878 | 264 | 7.4 |
| Plant C | 1187 | 53 | 2.2 |

## By production month (5 worst)
| production month | machines | failures | per 1,000 machine-months |
|---|---|---|---|
| 2025-01 | 291 | 179 | 59.7 |
| 2023-06 | 168 | 20 | 4.0 |
| 2023-03 | 168 | 22 | 4.0 |
| 2024-06 | 144 | 10 | 4.0 |
| 2023-04 | 182 | 22 | 3.9 |

## By test pressure (bar)
| pressure band | machines | failures | per 1,000 machine-months |
|---|---|---|---|
| 8.4-8.7 | 212 | 115 | 37.7 |
| 8.7-9.0 | 2215 | 118 | 2.7 |
| 9.0-9.3 | 2366 | 120 | 2.6 |
| above 9.3 | 124 | 5 | 1.9 |
| below 8.4 | 57 | 53 | 90.3 |
