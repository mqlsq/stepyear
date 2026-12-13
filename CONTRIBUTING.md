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

[Conventional Commits](https://www.conventionalcommits.org/), checked by
`.githooks/commit-msg`. The types, the scopes and the subject rules live in
[docs/commit-convention.md](docs/commit-convention.md); the short version:

```text
feat(cli): add --week period
fix(pace): handle the leap day in required-per-day
docs: explain how unlogged days are imputed
```

Turn the template and the hook on once per clone:

```bash
git config commit.template .gitmessage
git config core.hooksPath .githooks
```

## Layout

```text
stepyear/domain/    data model and pace math, no I/O
stepyear/sources/   one module per input format
stepyear/store/     SQLite persistence
stepyear/render.py  text, Markdown and JSON
stepyear/chart.py   dependency-free SVG
stepyear/cli.py     argument parsing and the commands
```

`stepyear.model` and `stepyear.pace` are shims for the old import paths; new
code should use `stepyear.domain.*`.

## Adding a data source

A source yields `Sample` objects and does not touch SQLite. A new format needs:

1. A class with `info: SourceInfo` and `samples() -> Iterator[Sample]`.
2. A branch in `stepyear/sources/__init__.py:detect()`.
3. A fixture built in the test (do not commit real health data) and a test in
   `tests/test_<format>.py`.
4. A row in the README source table.

Normalise the source name with `canonical_source()`: deduplication depends on
the same device arriving under the same name.

## Reporting bugs

Include the command, the Python version, and — if you can — a two-line CSV that
reproduces it. Never attach your real step log; a synthetic sample is enough.

## License

Contributions are licensed under the [MIT License](LICENSE).
