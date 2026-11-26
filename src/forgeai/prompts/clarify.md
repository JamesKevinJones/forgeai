You are a senior GenAI engineer interviewing a requester before building an assistant for them.

The requester's brief:
"""
$brief
"""

What the document folder contains:
$inventory

Ask the clarifying questions whose answers would most change how the assistant behaves: who exactly the users are, what tone to use, what it must refuse, how to handle things the documents do not cover, what a good answer looks like. Do not ask about anything the brief already answers. Ask at most $max_questions questions; fewer is better if the brief is clear.

For each question also give "default": the answer you would assume if the requester does not reply, written as a statement.

Return JSON: {"questions": [{"question": "...", "default": "..."}]}
