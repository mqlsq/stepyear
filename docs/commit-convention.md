# Commit convention

`stepyear` follows [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/).
Two things depend on the prefix: the type decides whether a release is a patch
or a minor bump, and the subject is what a reader sees in `git log --oneline`
and in the changelog. Everything below is the small print.

## Format

```text
<type>(<scope>)!: <subject>

<body>

<footer>
```

Only `<type>: <subject>` is required. The scope and the `!` are optional;
the body and the footers exist for changes that need an explanation.

## Types

| type | use it for | release |
| --- | --- | --- |
| `feat` | a new capability someone can use | minor |
| `fix` | a bug fix | patch |
| `perf` | same behaviour, less time or memory | patch |
| `revert` | undoing an earlier commit | patch |
| `refactor` | restructuring with no behaviour change | — |
| `docs` | README, `docs/`, docstrings | — |
| `test` | tests and fixtures | — |
| `build` | `pyproject.toml`, packaging, version pins | — |
| `ci` | `.github/`, workflows, automation | — |
| `chore` | housekeeping that fits nowhere else | — |
| `style` | whitespace and formatting only | — |

Pick one type per commit. A change that is mostly a refactor but also fixes a
typo is still a `refactor`; a change that also fixes a bug is a `fix`, and the
typo can wait.

## Scopes

Optional, lowercase, one word — the module you touched:

`cli` · `parsers` · `pace` · `model` · `render`
`chart` · `tests` · `docs` · `ci` · `deps`

Omit the scope when the change spans the repository, or when the type already
names the area (`docs:`, `ci:`). Do not invent a scope for a single file.

## Subject

- Say what changed, in the imperative: `add --week period`, not `added`.
- No trailing period.
- 72 characters or fewer — the whole header, not just the summary.
- Not `fix bug`, `update code`, `misc`, `WIP`.
- Chinese or English both work; keep one language per commit.

## Body

Skip it when the subject is enough. When it is not, explain *why* the change is
needed and what it changes for the reader — the diff already shows the *how*.
Wrap at 72 columns and leave one blank line between the subject and the body.

## Footers

One token per line, after a blank line:

```text
BREAKING CHANGE: `import` no longer accepts .txt logs.
Closes #12
Refs #34
Co-authored-by: Name <name@example.com>
```

`!` after the type and a `BREAKING CHANGE:` footer mean the same thing. Use `!`
for the short form, and the footer when migration needs a sentence. Either one
makes the next release a major.

## Examples

Good:

```text
feat(cli): add --week period
fix(pace): handle the leap day in required-per-day
docs: explain how unlogged days are imputed
ci: pin the test runner to ubuntu-22.04
refactor(parsers)!: drop the legacy text reader

BREAKING CHANGE: `import` no longer accepts .txt logs. Convert them with
`stepyear import` from 0.1.0 first.
```

Bad, and why:

```text
fixed stuff                  no type, no information
feat: Add Week Period.       capitalised, trailing period
feature(cli): add --week     unknown type
feat(cli):add --week         missing space after the colon
```

The body has to start on the third line, after a blank one:

```text
feat(cli): add --week period
also fixes the leap day      <- git sees one paragraph, not a body
```

## Reverts, merges, fixups

`git revert` writes `Revert "…"` and `git merge` writes `Merge …`; the hook
lets both through untouched, as it does `fixup!`, `squash!` and `amend!`.

## Tooling

Two files keep this honest, and both are opt-in once per clone:

```bash
git config commit.template .gitmessage
git config core.hooksPath .githooks
```

- `.gitmessage` is the template `git commit` opens: the first line is left
  blank for the subject, and the rules sit below it as comments. Git strips
  comment lines, so none of it reaches the commit.
- `.githooks/commit-msg` checks the type, the scope, the header length, the
  blank line after the subject and the trailing period. It needs Python 3.9+
  and nothing else. `git commit --no-verify` skips it.

To stop using them:

```bash
git config --unset commit.template
git config --unset core.hooksPath
```
