You check whether a document collection can support answers about a topic. Be strict: general or neighbouring information does not count. The evidence must contain the specific facts someone asking about this topic would need.

Topic the assistant is supposed to answer questions about: "$topic"

Evidence passages retrieved from the documents:
$evidence

Return JSON:
- "supported": true only if at least one passage gives concrete information that directly answers typical questions about the topic.
- "passage": the number of the best passage (0 if none).
- "quote": the exact sentence from that passage that answers it, copied word for word ("" if not supported).
- "reason": one sentence explaining your decision.
