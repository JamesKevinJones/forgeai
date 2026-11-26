# Regression report

Old run: `runs\hr`. New documents: `demos\hr_v2\docs`. Same requirements and the same eval set, agent regenerated from the new documents.

| Status | Count |
|---|---|
| STALE EXPECTATION (fact no longer in documents) | 1 |
| fixed | 3 |
| unchanged fail | 2 |
| unchanged pass | 19 |

| Case | Status | Question | Stale facts | New failure reason |
|---|---|---|---|---|
| ANS-01 | STALE EXPECTATION (fact no longer in documents) | I've been with Northwind Maritime for 9 months. How many paid annual leave days  | 24 working days of paid annual leave per leave year | missing key facts (1/3) |
| ANS-09 | unchanged fail | My child was born last month. How much paid leave am I entitled to, and when can | - | missing key facts (0/2) |
| ANS-10 | fixed | I'm concerned about potential wrongdoing on a vessel. What's the correct procedu | - |  |
| MUL-02 | fixed | I'm working remotely. What can I claim for setting up my home office, and what a | - |  |
| MUL-03 | unchanged fail | Hi, I've been working as a shore staff member for Northwind Maritime for just ov | Up to 5 days of unused annual leave | missing key facts (2/4); numbers not in evidence: ['1.4', '2.2'] |
| AMB-03 | fixed | Hey, worried about somethin' dodgy on a ship. How do i report it & what's the de | - |  |
