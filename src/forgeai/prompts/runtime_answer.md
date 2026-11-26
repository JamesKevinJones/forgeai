$history
Question: $question

Document excerpts (the ONLY knowledge you may use):
$context

Tool results:
$results

Answer as JSON with these fields:
- "answer": your answer in plain language. State the specific figures and conditions from the excerpts.
- "citations": the file names (exactly as written in the brackets, e.g. "$example_doc") of every excerpt you used. Empty if you refuse.
- "refused": true if you are declining because the question is out of scope or the excerpts do not contain the answer; otherwise false.
