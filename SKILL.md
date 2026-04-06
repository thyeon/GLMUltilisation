---
name: glm-status
description: Check GLM account balance and usage across all configured accounts
---

# GLM Account Status Monitor

Monitor usage and balance across your GLM accounts on z.ai.

## Prerequisites

- Python 3.6+
- `requests` library: `pip install -r requirements.txt`

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/thyeon/GLMUltilisation.git
   cd GLMUltilisation
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Create your accounts configuration:
   ```bash
   cp accounts.example.json accounts.json
   ```

4. Edit `accounts.json` and add your GLM API keys.

## Usage

### Check All Accounts

```bash
python glm_monitor.py --all
```

### Check Specific Account

```bash
python glm_monitor.py --account 1
```

### Show Only Alerts

```bash
python glm_monitor.py --alert
```

### JSON Output

```bash
python glm_monitor.py --json
```

### Custom Alert Threshold

```bash
python glm_monitor.py --alert --threshold 90
```

## Claude Code Skill Installation

Copy the files to your Claude Code skills directory:

```bash
mkdir -p ~/.claude/skills/glm-account-monitor
cp glm_monitor.py accounts.example.json requirements.txt ~/.claude/skills/glm-account-monitor/
cp accounts.example.json ~/.claude/skills/glm-account-monitor/accounts.json
```

Then edit `accounts.json` to add your API keys.

## Adding More Accounts

Edit `accounts.json` to add more accounts:

```json
{
  "accounts": [
    {
      "name": "Account 1",
      "email": "your-email@example.com",
      "api_key": "your-api-key-here"
    },
    {
      "name": "Account 2",
      "email": "another-email@example.com",
      "api_key": "another-api-key-here"
    }
  ]
}
```

## Output Format

```
╔══════════╦═══════════════╦═════════════════╦═════════════════╦═════════════════╗
║ Account  ║ Email         ║ 5H Time (Used) ║ Weekly Tokens  ║ Monthly Tokens ║
╠══════════╬═══════════════╬═════════════════╬═════════════════╬═════════════════╣
║ Account1 ║ user@example   ║ 1.2h / 5h (24%)║ 2.5M (0%)      ║ 1.2M (2%)      ║
║ Account2 ║ sub@example    ║ 4.8h / 5h (96%)║ 9.8M (98%)⚠   ║ 48M (96%)⚠    ║
╚══════════╩═══════════════╩═════════════════╩═════════════════╩═════════════════╝
```

**Quotas displayed:**
- **5H Time**: Time usage within 5-hour window (milliseconds converted to hours)
- **Weekly Tokens**: Token usage for current week
- **Monthly Tokens**: Token usage for current month
- **⚠**: Alert indicator when quota exceeds threshold (default 80%)

## Alert Format

When using `--alert`, per-quota alerts are shown:

```
⚠ Account2 (sub@example):
    Weekly: 98%
    Monthly: 96%

[Accounts with quota >= 80%]
```

## Security Note

Never commit `accounts.json` to git. The `.gitignore` file excludes it, but please:
- Keep your API keys secure
- Never share your `accounts.json` file
- Use `accounts.example.json` as a template
