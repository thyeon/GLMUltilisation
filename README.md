# GLM Account Monitor

Monitor usage and quota balance across multiple GLM accounts on z.ai.

## Features

- Check quota usage for all configured accounts
- Visual progress bars for time and token quotas
- Alert notifications when quotas exceed thresholds
- JSON output for integration with other tools
- Support for time, weekly tokens, and monthly tokens quotas

## Installation

```bash
# Clone the repository
git clone https://github.com/thyeon/GLMUltilisation.git
cd GLMUltilisation

# Install dependencies
pip install -r requirements.txt

# Create your accounts configuration
cp accounts.example.json accounts.json
```

## Configuration

Edit `accounts.json` and add your GLM API keys:

```json
{
  "accounts": [
    {
      "name": "Account 1",
      "email": "your-email@example.com",
      "api_key": "your-api-key-here"
    }
  ]
}
```

## Usage

```bash
# Check all accounts
python glm_monitor.py --all

# Check specific account by number
python glm_monitor.py --account 1

# Show only accounts exceeding threshold
python glm_monitor.py --alert

# Output as JSON
python glm_monitor.py --json

# Custom alert threshold
python glm_monitor.py --alert --threshold 90
```

## Quotas Monitored

| Quota Type | Description |
|------------|-------------|
| 5H Time | Time usage within 5-hour window |
| Weekly Tokens | Token usage for current week |
| Monthly Tokens | Token usage for current month |

## Security

**Important**: Never commit your `accounts.json` file to git. The repository includes `.gitignore` to prevent this, but please:

- Keep API keys secure
- Use `accounts.example.json` as a template
- Never share your `accounts.json` file

## License

MIT
