You are cataloguing one document for a team that will build a question-answering assistant on top of it.

Document name: $name
Document type: $kind

Document text (may be truncated):
"""
$text
"""

Return JSON with:
- "summary": one sentence saying what the document is.
- "topics": 5 to 12 short noun phrases naming the specific subjects this document gives concrete information about (for example "annual leave entitlement", "hotel cost caps"). Only list subjects the text actually covers.
