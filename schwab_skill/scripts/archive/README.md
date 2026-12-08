# Archived scripts

These files are not imported, not scheduled, and not named by the dashboard, the tests, or the docs. They were research and one-off operator commands. They stay here so a person can still run one. Nothing in the scan, the paper books, or order placement calls them.

Run one from `schwab_skill/`:

```bash
python scripts/archive/<script>.py
```

Each script finds the skill root by walking up to `main.py`, so the extra `archive/` directory does not change where it reads config.

`old-logan-capital/` at the repo root is a separate site and is not part of this archive.
