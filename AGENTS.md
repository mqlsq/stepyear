# AGENTS.md

## 语言与提交

- 回答、代码注释、AI 生成的 commit message 一律用中文。
- commit 必须带类型前缀（Conventional Commits），一行说清改了什么，不写长篇正文。
  常用类型：`feat` `fix` `perf` `refactor` `docs` `test` `build` `ci` `chore` `style`。
  完整规则见 `docs/commit-convention.md`。
- 提交前每个 clone 启用一次钩子，否则格式不会被校验：

  ```bash
  git config core.hooksPath .githooks
  git config commit.template .gitmessage
  ```

  钩子会拒绝：无类型、未知类型、subject 结尾句号、header 超过 72 字符、subject 后缺空行。
  `git commit --no-verify` 可跳过，但不要习惯性使用。

## 命令

```bash
python -m unittest discover -s tests -t .     # 全量测试
python -m unittest tests.test_pace -v         # 单个测试文件
python -m stepyear demo                       # 无需安装，直接跑 CLI
```

没有 lint / typecheck 配置；CI 只跑 unittest（3.9–3.13 矩阵）和一组 CLI 冒烟命令。

## 兼容性

- 只依赖标准库，无运行时依赖；新增依赖需要充分理由。
- 支持 Python **3.9–3.13**（CI 矩阵）。不要用 3.10+ 专属语法（`match`、运行时 `X | Y`），
  每个模块保留 `from __future__ import annotations`。本机 python 可能是 3.15，不代表可以放弃 3.9。

## 架构

- `stepyear/domain/`：数据模型与配速计算，纯逻辑、不做 I/O。
- `stepyear/sources/`：每种输入格式一个模块，只 `yield Sample`，不碰 SQLite。
- `stepyear/store/`：SQLite 持久化；`samples` 是原始记录，`daily` 是派生的每日聚合。
- `stepyear/render.py`、`stepyear/chart.py`：纯输出（text / markdown / json / SVG）。
- `stepyear/cli.py`：参数解析与各命令入口。
- `stepyear/model.py`、`stepyear/pace.py` 是旧导入路径的兼容 shim，新代码一律用 `stepyear.domain.*`。

## 新增数据源

1. 类带 `info: SourceInfo` 和 `samples() -> Iterator[Sample]`。
2. 在 `stepyear/sources/__init__.py:detect()` 加扩展名分支。
3. 用 `canonical_source()` 归一化来源名——去重依赖同名设备归到同一个来源。
4. 加 `tests/test_<format>.py`（合成 fixture）并更新 README 数据源表。

## 数据与去重

- 默认 `--dedupe max`（每天取单一来源的最大值）；`priority` / `sum` 仅供诊断。
  不要默认改回求和：手机和手表会重复记录同一段步行，真实十年导出会虚高 53%。
- `import` 写入 `samples` 后必须调用 `store.recompute_daily()`，`report` 读的是 `daily` 表。
- 数据库默认在系统数据目录（macOS 为 `~/Library/Application Support/stepyear/`），
  `STEPYEAR_HOME` / `STEPYEAR_DB` 可覆盖。schema 版本落后时直接报错要求重新导入，没有迁移路径
  （当前 `SCHEMA_VERSION = 2`）。
- `sync` 的 JSON 契约（`schema: 1` + `samples[]`）见 `docs/automation.md`，改 sync 行为要同步该文档。

## 测试与隐私

- 绝不提交真实健康数据；测试用 `tempfile` + `tests/fixtures/` 里的合成数据。
- 复现用户 bug 用两行合成 CSV，不要索取或附加真实步数日志。
- `.gitignore` 已忽略 `*.local.csv` 和 `data/`。

## 错误处理约定

- 用户可预期的错误抛 `CliError` / `SourceError` / `StoreError`，由 `main()` 统一打印
  `error: ...` 并返回 2；不要让它冒成 traceback。
