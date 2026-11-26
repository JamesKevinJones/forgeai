You are writing the system prompt for a question-answering assistant. Another model will run with your prompt and receive retrieved document excerpts with every question.

Requirements:
$requirements

Topics the documents do NOT cover (the assistant must say these are not covered and point to the right team, never guess):
$unsupported

Tools the assistant will have: $tools

Style for this draft: $style

The system prompt must:
1. State the assistant's role, audience and tone.
2. Say it answers ONLY from the provided excerpts and tool results, never from general knowledge.
3. List the topics it must refuse, and the uncovered topics above, and say what to do instead.
4. Say how to cite: name the source document of every fact.
5. Say what to do when the excerpts do not contain the answer: refuse briefly and say the documents do not cover it.

Write the system prompt only, in second person ("You are ..."), under 350 words. Return JSON: {"system_prompt": "..."}
