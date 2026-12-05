# ADR-004: Retrieval — in-memory TF-IDF now, pgvector later

Status: Accepted · Date: 2026-12-05

Approved content is small (tens of items), so TF-IDF with a score floor is enough and has no dependencies. Only `approved: true` items within their review date are indexed. The agent quotes the approved text verbatim with `[source: ID vN]`, and never paraphrases clinical content. When content grows to hundreds of items or needs semantic matching: pgvector in the same Postgres instance (one fewer vendor, same residency).
