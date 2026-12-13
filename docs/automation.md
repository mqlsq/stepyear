# Keeping stepyear up to date for free

The full export is fine once a month, but it is a manual chore. This is the
free, no-third-party-app setup: an Apple Shortcut writes step samples to iCloud
Drive every morning, and a `launchd` job on the Mac imports them.

## 1. The JSON contract

`stepyear sync` reads raw samples so it can dedupe exactly like the full
export does:

```json
{
  "schema": 1,
  "samples": [
    {
      "start": "2026-12-12T08:00:00+08:00",
      "end": "2026-12-12T09:00:00+08:00",
      "value": 4123,
      "source": "Apple Watch"
    }
  ]
}
```

`source` matters: it is what lets `stepyear` avoid counting the same walk twice.
Keep the name the 健康 app uses (`Apple Watch`, `iPhone`, `华为运动健康`,
`小米运动健康`).

A hand-written daily total is also accepted:

```json
{"days": [{"date": "2026-12-12", "steps": 8412}]}
```

## 2. Build the shortcut

In 快捷指令 on the iPhone:

1. **查找健康样本** — type 步数, filter `开始日期` is in the last 7 days.
2. **重复** with each sample:
   - **字典** with `start`, `end`, `value`, `source` taken from the sample.
   - **添加到变量** `samples`.
3. **字典** with `schema` = 1 and `samples` = the variable.
4. **获取字典中的值** → **存储文件**, destination
   `iCloud Drive/stepyear/inbox/`, filename `{{Date}}.json`, overwrite on.

Then 自动化 → 时间 → 07:00 → 每天 → 运行时不询问.

Seven days rather than one is deliberate: iOS protects HealthKit data while
the phone is locked, so a run that lands at the wrong moment can come back
empty. Re-sending a week makes the miss harmless, because `sync` is
idempotent.

## 3. Import on the Mac

```bash
stepyear sync --inbox "$HOME/Library/Mobile Documents/com~apple~CloudDocs/stepyear/inbox"
```

Files that were read are moved to `inbox/processed/`.

To run it every hour, save this as
`~/Library/LaunchAgents/com.stepyear.sync.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.stepyear.sync</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/local/bin/stepyear</string>
    <string>sync</string>
    <string>--inbox</string>
    <string>/Users/CHANGE_ME/Library/Mobile Documents/com~apple~CloudDocs/stepyear/inbox</string>
  </array>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.stepyear.sync.plist
```

## 4. Check it

```bash
stepyear doctor --days 14
```

`last 14 days: complete` means the chain is working.
