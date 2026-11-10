# Architecture

Small on purpose. The output is a 2,000-word writeup and one public Kaggle notebook, so the repo exists to make every number in that writeup reproducible.

## Flow
1. **Data.** `scripts/get_data.sh` downloads the competition CSVs into `data/raw/` (gitignored). In a Kaggle notebook the data is already mounted at `/kaggle/input/nfl-big-data-bowl-2027`. `bowl.paths.rawDataDir()` picks the right one.
2. **Code.** `src/bowl/` holds loaders, features and models as importable functions with docstrings and tests.
3. **Runs.** Notebooks in `notebooks/` call `src/bowl/` and write small outputs to `results/`.
4. **Writeup.** Drafts in `writeup/` quote only numbers from `results/`.
5. **Submission.** Tyler builds the public Kaggle notebook from `src/bowl/` and submits the writeup on Kaggle.

## Gates
- `scripts/check_docs.sh`: docstrings at 100% on `src/bowl`, ruff, task-history frontmatter.
- `scripts/check_tests.sh`: pytest.
- Both run as Claude Code Stop hooks and in CI (`.github/workflows/ci.yml`, job `checks`). CI also runs gitleaks (job `secrets`).

## Open decisions
- The question and position group: due 2026-11-24.
- The stack beyond polars and matplotlib waits for that choice.
