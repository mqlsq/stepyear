# Contributing to stepyear

Thanks for taking a look. This is a small tool and it should stay small — the
bar for a new feature is "it makes the daily decision clearer", not "it adds
another metric".

## Setup

```bash
git clone https://github.com/mqlsq/stepyear.git
cd stepyear
python -m unittest discover -s tests -t . -v   # no dependencies to install
```

Python 3.9+ is supported. There are no runtime dependencies and the project
would like to keep it that way; a PR that adds one needs a good reason.

## Before opening a PR

- Tests pass: `python -m unittest discover -s tests -t .`
- New behaviour has a test. Bug fixes get a regression test.
- Public functions have type hints and a short docstring.
- The CLI stays backwards compatible within a minor version.

## Commit messages

Conventional Commits:

```text
feat: add --week period
fix: handle leap day in required-per-day
docs: explain imputation
```

## Adding a data format

`stepyear/parsers.py` dispatches on file extension. A new format needs:

1. A `read_<format>(path) -> list[DayRecord]` function.
2. A branch in `load()`.
3. A fixture under `tests/fixtures/` and a test in `tests/test_parsers.py`.
4. A row in the README data table.

## Reporting bugs

Include the command, the Python version, and — if you can — a two-line CSV that
reproduces it. Never attach your real step log; a synthetic sample is enough.

## License

Contributions are licensed under the [MIT License](LICENSE).
