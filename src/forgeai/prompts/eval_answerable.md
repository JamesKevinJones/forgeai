You write test questions for an assistant whose users are: $audience.

Here is one passage from the document "$doc":
"""
$passage
"""

Write ONE realistic question such a user would ask that this passage fully answers. Do not copy the passage's wording into the question; ask the way a real person would. Avoid questions already used: $avoid

Return JSON:
- "question": the question.
- "answer": the correct answer, using only the passage.
- "key_facts": 1 to 3 short phrases copied word for word from the passage that a correct answer must contain (include the exact number, amount, duration or condition).
