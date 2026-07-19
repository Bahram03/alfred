---
name: alfred-second-brain
description: Use when capturing durable knowledge, recalling past decisions or lessons, ingesting a source, or maintaining Bahram's ~/second-brain wiki.
---

# Alfred Second Brain

The vault path is `second_brain.root` in `./bin/alfred state`. It uses immutable
`raw/` sources and LLM-maintained `wiki/` articles.

For capture, run `./bin/alfred capture` with a descriptive title, complete source content, and a stable topic. Then compile the new raw source:

1. Read `wiki/index.md` under the configured brain root and related articles.
2. Merge into an existing article when the core thesis matches; otherwise create `wiki/<topic>/<concept>.md`.
3. Include Sources, Raw, and Updated metadata with correct relative links.
4. Cascade material changes into related articles and cross-links.
5. Update `wiki/index.md` and append an ingest entry to `wiki/log.md`.

For recall, search compiled wiki articles first with `./bin/alfred recall`, read the matched files, and cite those files. Do not answer from model memory when the wiki has relevant knowledge.

Never edit an existing raw source.
