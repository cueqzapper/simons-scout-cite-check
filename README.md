# cite-check

Opens the https links cited in a research note or paper and lists, for every number in the text,
which of the linked pages contain it. For authors before they submit, and for reviewers.

```
python3 cite_check.py paper.md
python3 cite_check.py research.json      # also recomputes the market sizing
cat paper.md | python3 cite_check.py - --json
python3 test_cite_check.py               # offline tests
```

Python 3.9+, standard library only. PDF pages need the `pdftotext` program (poppler).

## What a result means
- "found in [2]": the number occurs in that page. It may mean something else there. Read it.
- "NOT FOUND": derived, assumed, written differently, behind a script or bot wall, or wrong.
- A source with `little or no text` could not really be read (many sites answer scripts with an empty page).

## Limits
- Whole numbers below 10 are ignored (`--min`). Words like "three million" are not understood.
- "7.500" and "7,500" are read as seven thousand five hundred (three digits after a separator).
- No JavaScript is run. At most 20 sources and 5 MB per source.
- Cited links are untrusted: only https is opened, and hosts resolving to non-public addresses are
  refused (also after redirects). This check is not proof against DNS rebinding; do not run it on a
  machine with sensitive internal services without a network sandbox.

MIT licence.
