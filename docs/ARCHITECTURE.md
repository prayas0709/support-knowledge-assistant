# Architecture and decisions

```
question -> retrieval (BM25 + phrase + how-to bias) -> top 3 passages
         -> confidence = idf-weighted share of question terms found in the best passage
         -> below tau?  refuse + queue for review
         -> else answer = most relevant paragraphs (same doc), cited [1..3]
            (confidence < tau + 0.15 -> answered, but also queued)
SQLite: queries (answer, confidence, review_status, reviewer_answer ...)
```

## Decisions
- **BM25 from scratch, no vector DB.** Corpus is 107 passages; BM25 is transparent and debuggable in an interview. Embeddings are the documented next step.
- **Extractive answers.** Cannot hallucinate; trade-off is clunkier answers. The generator is one method so an LLM can replace it.
- **Refusal is a first-class outcome.** A wrong answer costs more than "I don't know, a human will answer". Words the corpus never uses count as strong evidence of an off-topic question.
- **Threshold tuned on dev, reported on test.** The sweep is in the report so the cost of each threshold is visible.
- **Human corrections are served for the exact same normalised question.** Simple and safe; fuzzy matching of past corrections would be the next step but risks serving a wrong correction.
- **Citations link to the source file** in the public repo, not a guessed website URL.

## Known limits
- Lexical confidence cannot separate in-scope from out-of-scope questions that share vocabulary.
- 86 eval questions written by me, not from real users.
- No auth on the review queue: a real deployment needs reviewer accounts.
- Single-process SQLite, fine for a demo.
