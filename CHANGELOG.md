# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Commit convention in [docs/commit-convention.md](docs/commit-convention.md),
  a `.gitmessage` template, and a dependency-free `commit-msg` hook.

## [0.2.0] - 2026-12-13

### Added

- `stepyear import` reads Apple Health exports directly (`.zip` or bare XML),
  streaming the XML instead of loading it: a 945 MB, 2.5-million-record export
  imports in about 20 seconds with a 260 MB peak.
- SQLite store with incremental imports: a file is hashed and skipped when
  nothing changed, and re-importing never duplicates samples.
- Source normalisation and per-day deduplication. Apple Health records the same
  walk on the phone and the watch; summing both inflated a real ten-year export
  by 53%. `--dedupe max` (default), `priority` and `sum` are available.
- Identical `(start, end, source)` records are treated as revisions and the
  higher value wins, which is how 小米运动健康 rewrites an hour it has already
  written.
- `stepyear sync` reads shortcut JSON from an inbox directory; `stepyear doctor`
  reports sources, coverage and how much deduplication removed.
- Huawei Health and Xiaomi Health are supported by syncing them into Apple
  Health, so no vendor-specific parser is needed.
- Domain layer split into `stepyear/domain/`; the old `stepyear.model` and
  `stepyear.pace` imports still work.

### Fixed

- `projected` now divides the same total the rest of the report uses, so
  `--missing zero` no longer produces a projection that contradicts `pace`.
- The chart line starts at the plot origin instead of the SVG's left edge.
- Invalid input (bad date, bad goal, unreadable file) prints `error: ...` and
  exits 2 instead of dumping a traceback.

### Changed

- The CLI reports errors without tracebacks; tests were updated to the new
  contract.

## [0.1.0] - 2026-12-12

### Added

- `stepyear report` with `--goal`, `--year`, `--as-of`, `--format` and `--chart`.
- `stepyear import` to convert legacy text logs into a single CSV.
- `stepyear demo` with deterministic sample data.
- CSV reader (`date,steps`) and legacy log reader.
- Explicit handling of unlogged days: `--missing average` (default) or `zero`.
- Dependency-free SVG chart (cumulative steps against the target line).
- JSON and Markdown output for CI and README embedding.
- 49 unit tests, stdlib `unittest` only.

[Unreleased]: https://github.com/mqlsq/stepyear/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/mqlsq/stepyear/releases/tag/v0.2.0
[0.1.0]: https://github.com/mqlsq/stepyear/releases/tag/v0.1.0
