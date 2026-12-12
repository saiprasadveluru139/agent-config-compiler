# Contributing

Thanks for considering a contribution.

## Setup

```bash
pip install -e ".[dev]"
pytest
```

All tests must pass before a change is merged. New behaviour needs new
tests, and names in the code are full descriptive words — no abbreviations
a new reader would need a glossary for.

## What is most useful right now

- New client targets: a target is one entry in `target_definitions.py`
  plus, for a new file encoding, one renderer in `compiler.py`. Please
  verify the target's file layout against the client's own documentation
  and include a test that parses the generated file back.
- New lint rules with the same precision bar as the existing ones: every
  rule needs a false-positive test (a configuration that looks similar
  but must NOT be flagged) alongside the case it catches.
- Reports of dialect differences between clients — a field one client
  requires and another rejects — with a link to the client's docs.

## Pull requests

Keep each pull request to one logical change, describe the behaviour
before and after, and update the CHANGELOG under an "Unreleased" heading
when the change is user-visible.
