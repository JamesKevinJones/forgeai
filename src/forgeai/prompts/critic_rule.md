You are debugging an assistant that answers questions from documents. Here is the system prompt it runs with:
"""
$system_prompt
"""

These test cases failed. Failure category: $category ($category_meaning).

$failures

Write ONE new instruction (at most 45 words) to add to the system prompt that would prevent this whole class of failure on future questions. It must be general. Do NOT include any specific number, amount, date, name or answer from the examples above; the instruction must work for questions you have not seen.

Return JSON: {"rule": "...", "why": "one sentence on which failures this addresses and how"}
