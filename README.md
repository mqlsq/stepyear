# stepyear

**Know whether you're on pace for your yearly step goal — and what tomorrow actually needs.**

[![CI](https://github.com/mqlsq/stepyear/actions/workflows/ci.yml/badge.svg)](https://github.com/mqlsq/stepyear/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

<picture>
  <source srcset="docs/demo.svg" type="image/svg+xml">
  <img src="docs/demo.png" alt="stepyear report chart: cumulative steps against the yearly target line">
</picture>

A yearly step goal is not a number you check in December. It is a pace you live
with in March. `stepyear` answers three questions from a log of daily counts:

- Am I ahead or behind **right now**?
- At this rate, where do I **finish** the year?
- What do I need **per day** for the rest of the year to still make it?

No account, no sync, no telemetry. One file in, one report out.

## Install

Not on PyPI yet — install straight from the repository:

```bash
pipx install git+https://github.com/mqlsq/stepyear
```

Or run it from a clone, with no install step and no dependencies beyond the
standard library:

```bash
git clone https://github.com/mqlsq/stepyear.git
cd stepyear
python -m stepyear demo
```

## Quick start

```bash
stepyear demo                      # see what it does, with generated data
stepyear report -d steps.csv       # your own data
stepyear report -d steps.csv --chart year.svg
```

```text
stepyear · 2026 · goal 10,000/day

  as of        2026-08-15  (day 227 of 365)
  steps        2,170,618 recorded
  est. total   2,403,562  (232,944 for 22 unlogged days)
  target       2,270,000
  pace         +133,562  (ahead)
  average      10,588 / day
  remaining    138 days
  needed       9,032 / day
  projected    3,864,759 by Dec 31
  progress     [██████████████░░░░░░░░] 65.9%
  coverage     205 / 227 days recorded
```

## Why not just count steps?

Because "1,234,567 steps this year" is not actionable. It does not tell you
whether to take the stairs tomorrow. Two derived numbers do:

| Number | Question it answers |
| --- | --- |
| `pace` | Am I ahead or behind today? |
| `needed` | What must tomorrow look like for the rest of the year? |

`projected` answers the third: if nothing changes, where do I land on Dec 31.

## Data

### CSV

The lingua franca — export from anywhere:

```csv
date,steps
2026-01-01,10234
2026-01-02,9871
```

Dates accept `YYYY-MM-DD`, `YYYY/MM/DD` or `YYYY.MM.DD`. The header is optional.

### Legacy log

`stepyear` also reads the plain-text log written by an earlier personal script
(one `====`-delimited block per day):

```text
=============================
 日期:2024年01月30日 22时40分
 [日步数统计]
   今日步行 10901 步
=============================
```

Convert a whole directory to CSV once:

```bash
stepyear import -l logs/2023/*.txt logs/2024/*.txt -o steps.csv
```

## Missing days

A log is never complete. Treating an unlogged day as zero produces absurd
advice ("walk 18,788 steps a day for the rest of the year"), so by default
missing days are counted at your recorded average, and the report says how many
were filled and at what value.

Prefer the strict reading? Pass `--missing zero`.

```bash
stepyear report -d steps.csv --missing zero
```

## Output formats

| Flag | Use |
| --- | --- |
| `--format text` | terminal (default) |
| `--format markdown` | README, PR comment, CI summary |
| `--format json` | scripts, dashboards, `jq` |
| `--chart out.svg` | dependency-free SVG chart |

Embed the table in a README and refresh it from a scheduled workflow:

```yaml
- run: stepyear report -d steps.csv --format markdown >> $GITHUB_STEP_SUMMARY
```

## How the math works

For a year with `D` days, a goal of `g` steps/day and `e` elapsed days:

```text
goal_total  = D * g
expected    = e * g
delta       = total - expected
needed      = (goal_total - total) / (D - e)
projected   = (total / e) * D
```

`total` is the recorded sum plus the imputation for unlogged days (0 when
`--missing zero`). Everything else follows.

## Roadmap

- [ ] Publish to PyPI
- [ ] `--week` / `--month` periods, not just years
- [ ] Read Apple Health `export.xml` directly
- [ ] A GitHub Action that updates a README badge
- [ ] Streaks and best/worst month

## Contributing

Issues and PRs are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Security reports: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Liu Shaoqiu
