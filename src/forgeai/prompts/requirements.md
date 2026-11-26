You write the requirements document for an assistant that will answer questions ONLY from a fixed set of documents.

Brief from the requester:
"""
$brief
"""

Clarifying questions and the answers we will use:
$qa

What the document folder contains:
$inventory

Write the requirements as JSON:
- "agent_name": short name for the assistant.
- "purpose": one or two sentences.
- "audience": who will use it.
- "tone": how it should sound.
- "must_answer_topics": 4 to 10 items, one per subject the brief asks the assistant to handle, in the brief's order, as short phrases. Cover EVERY subject the brief names, even ones the documents may not cover (another step checks coverage). Do not split one subject into many sub-topics.
- "must_refuse_topics": subjects the assistant must decline (from the brief and the answers), plus anything clearly outside the documents' domain.
- "answer_style": how answers should be formatted and cited.
- "assumptions": assumptions you made that the requester did not state.
