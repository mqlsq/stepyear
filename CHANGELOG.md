# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/mqlsq/stepyear/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/mqlsq/stepyear/releases/tag/v0.1.0
