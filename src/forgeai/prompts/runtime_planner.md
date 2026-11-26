Decide which tool calls are needed to answer the user's question. Use a tool only when the excerpts below do not already give the exact answer, or when arithmetic or today's date is needed.

Question: $question

Document excerpts already retrieved:
$context

Tool results so far:
$results

Available tools (name: what it does | what to put in "input"):
$tools

Return JSON {"calls": [{"tool": "<name>", "input": "<input>"}]} with at most 3 calls, or {"calls": []} if nothing more is needed.

Rules:
- If the question asks for a date ("when will it arrive", "by what date", "if we order today"), call current_date with the number of days to add (for example a lead time) as input. Never answer "in N days" when a date is asked for.
- For totals, surcharges or any arithmetic, call the calculator with a plain expression built only from numbers in the excerpts or tool results.
- For a specific item, code or part number, look it up exactly as the user wrote it. If the lookup finds no match, do not look up a different item instead.
