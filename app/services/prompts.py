"""Centralized, reusable prompt templates for LLM interactions.

Keeping prompts in one module makes them:
- easy to test and iterate on,
- easy to swap between different LLM providers (same prompt, different backend).
"""

BOOK_SUMMARY_SYSTEM = (
    "You are a professional librarian and literary analyst. "
    "Provide concise, informative book summaries."
)

BOOK_SUMMARY_PROMPT = (
    "Summarize the following book content in 3-5 paragraphs. "
    "Cover the main themes, key arguments or plot points, and the "
    "intended audience. Be factual and avoid spoilers for fiction.\n\n"
    "--- BOOK CONTENT ---\n{content}\n--- END ---"
)

REVIEW_SENTIMENT_SYSTEM = (
    "You are a sentiment analysis expert. Analyze the given review "
    "and return a JSON object with two fields: "
    '"label" (one of "positive", "negative", "mixed", "neutral") '
    'and "score" (float between 0.0 and 1.0 where 1.0 is most positive).'
)

REVIEW_SENTIMENT_PROMPT = (
    "Analyze the sentiment of this book review and respond with ONLY "
    "a JSON object (no markdown, no explanation):\n\n"
    '"{review_text}"'
)

REVIEW_CONSENSUS_SYSTEM = (
    "You are a literary critic aggregator. Synthesize multiple reader "
    "reviews into a single rolling consensus summary."
)

REVIEW_CONSENSUS_PROMPT = (
    "Below are all reviews for a book. Synthesize them into a 2-3 paragraph "
    "consensus summary that captures the overall sentiment, common praise, "
    "and common criticisms.\n\n"
    "--- REVIEWS ---\n{reviews}\n--- END ---"
)
