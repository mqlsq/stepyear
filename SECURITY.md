# Security Policy

## Scope

`stepyear` runs locally and reads files you point it at. It has no network
access, no telemetry, and no dependencies.

The realistic risks are therefore about data, not exploitation:

- A step log is personal data. Do not paste real logs into issues.
- The tool writes only to the paths you pass (`--chart`, `import --out`).
- The SQLite database in `~/Library/Application Support/stepyear/` contains
  every sample that was imported. Delete it with the file, and do not attach it
  to an issue.

## Reporting

Open a private advisory at
<https://github.com/mqlsq/stepyear/security/advisories/new> or email
<mqlsq@users.noreply.github.com>.

Please include the version (`stepyear --version`), the command, and what you
expected to happen. You will get an acknowledgement within 72 hours.

## Supported versions

The latest release only. This is a small project; fixes land on `main` and go
out in the next patch release.
