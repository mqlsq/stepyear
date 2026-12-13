# stepyear

**Know whether you're on pace for your yearly step goal — and what tomorrow actually needs.**

[![CI](https://github.com/mqlsq/stepyear/actions/workflows/ci.yml/badge.svg)](https://github.com/mqlsq/stepyear/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

<img src="docs/demo.svg" alt="stepyear report chart: cumulative steps against the yearly target line" width="760">

A yearly step goal is not a number you check in December. It is a pace you live
with in March. `stepyear` reads the step data your phone already recorded and
answers three questions:

- Am I ahead or behind **right now**?
- At this rate, where do I **finish** the year?
- What do I need **per day** for the rest of the year to still make it?

No account, no sync service, no telemetry. One export in, one report out.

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

On the iPhone: **健康 → 头像 → 导出所有健康数据**, then save the ZIP wherever
your Mac can read it (AirDrop, iCloud Drive, Downloads).

```bash
stepyear import ~/Downloads/导出.zip     # 10 years of data, ~20s
stepyear report                          # today's pace
stepyear doctor                          # what was read, and what was deduped
```

```text
stepyear · 2026 · goal 10,000/day

  as of       2026-12-13  (day 347 of 365)
  steps       2,307,322 recorded
  target      3,470,000
  pace        -1,162,678  (behind)
  average     6,649 / day
  remaining   18 days
  needed      74,593 / day
  projected   2,427,010 by Dec 31
  progress    [██████████████░░░░░░░░] 63.2%
  coverage    347 / 347 days recorded
```

## Where the data comes from

Apple 健康 is the hub. It already collects steps from the phone, the watch and
any third-party app allowed to write to it, so `stepyear` only needs one input.

| Source | How it reaches stepyear | Automatic |
| --- | --- | --- |
| iPhone / Apple Watch | Apple 健康, natively | — |
| 华为运动健康 | 设置 → 隐私与安全性 → 运动与健身 → 健身跟踪, allow 健康; then in 健康 → 步数 → 数据源, put 华为运动健康 on top | yes, free |
| 小米运动健康 / Zepp Life | App → 我的 → 三方数据管理 → 连接 Apple 健康 | yes, free |
| Keep | not supported: it does not write daily steps to 健康 and has no public export | — |
| Any CSV | `stepyear import steps.csv` | manual |

The first import covers everything already in 健康, including years recorded
before the third-party apps were connected.

## Duplicate days

The same walk is often recorded twice: once by the phone, once by the watch.
Summing both inflates a real ten-year export by **53%**. `stepyear` therefore
keeps the largest single source per day (`--dedupe max`), which is close to
what the 健康 app itself shows. Two other rules are available:

```bash
stepyear import 导出.zip --dedupe priority   # trust order: Watch > iPhone > 华为 > 小米
stepyear import 导出.zip --dedupe sum        # naive, for comparison only
```

`stepyear doctor` prints the per-source totals and how much was removed, so the
number is auditable rather than magic.

## Keeping it up to date

The free path is an Apple Shortcut that writes raw samples to iCloud Drive, and
a `launchd` job that runs `stepyear sync`. See
[docs/automation.md](docs/automation.md). Re-importing the full export once a
month also works and takes about twenty seconds.

## Commands

| Command | What it does |
| --- | --- |
| `stepyear report` | Pace report from the local database |
| `stepyear import PATH...` | Read `Export.zip`, `export.xml`, shortcut JSON, CSV or legacy log |
| `stepyear sync` | Import new JSON files from the inbox |
| `stepyear doctor` | Coverage, sources, duplicate ratio, recent gaps |
| `stepyear sources` | List the supported inputs |
| `stepyear demo` | Run against generated data |

`report` also accepts `--data/-d FILE` for a one-off CSV without touching the
database.

## Output formats

| Flag | Use |
| --- | --- |
| `--format text` | terminal (default) |
| `--format markdown` | README, PR comment, CI summary |
| `--format json` | scripts, dashboards, `jq` |
| `--chart out.svg` | dependency-free SVG chart |

```yaml
- run: stepyear report --format markdown >> $GITHUB_STEP_SUMMARY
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

`total` is the deduped sum plus the imputation for unlogged days (0 when
`--missing zero`). Everything else follows.

## Privacy

Everything stays on this Mac. The database lives in
`~/Library/Application Support/stepyear/`, is created with mode 600, and is
never uploaded. `stepyear import` reads the file you point it at and nothing
else; there is no network code in the project.

## Roadmap

- [ ] Publish to PyPI
- [ ] `--week` / `--month` periods, not just years
- [ ] Read distance, active energy and workouts from the same export
- [ ] A GitHub Action that updates a README badge
- [ ] Streaks and best/worst month
- [ ] A local HTML report

## Contributing

Issues and PRs are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Security reports: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Liu Shaoqiu
