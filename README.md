# nfl-bdb-2027

NFL Big Data Bowl 2027 entry: Combine tracking to NFL performance.

## Setup
```bash
uv sync
bash scripts/get_data.sh   # needs a Kaggle API token in ~/.kaggle/kaggle.json
```

## Checks
```bash
bash scripts/check_docs.sh
bash scripts/check_tests.sh
```

See `CLAUDE.md` for the rules and `docs/ARCHITECTURE.md` for how it fits together.
