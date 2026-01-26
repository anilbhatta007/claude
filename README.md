# Remitly.ca Form Automation

Automates the money transfer flow on [remitly.ca](https://www.remitly.com/ca/en/canada) using Playwright (Python). Fills in login, transfer amount, delivery/payment method, sender/receiver details across 8-10 pages.

## Setup

```bash
# 1. Create a virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Install Playwright browsers
playwright install chromium
```

## Configuration

Edit `user_data.txt` with your details:

```
email = your_email@example.com
password = your_password
send_to_country = India
amount_to_send = 100
delivery_method = bank_deposit
payment_method = interac
sender_first_name = John
sender_last_name = Doe
sender_address = 123 Main Street
sender_city = Toronto
sender_province = Ontario
sender_postal_code = M5V 1A1
sender_phone = 4161234567
sender_date_of_birth = 1990-01-15
receiver_first_name = Jane
receiver_last_name = Doe
receiver_phone = 9876543210
receiver_account_number = 1234567890
receiver_bank_code = SBIN0001234
interac_email = your_interac_email@example.com
```

## Usage

```bash
# Run headless (no browser window)
python automate_remitly.py

# Run with visible browser (recommended for first run)
python automate_remitly.py --headed

# Use a different data file
python automate_remitly.py --data another_data.txt
```

The script **pauses before the final confirm step** so you can review screenshots in the `screenshots/` folder. Press Enter to proceed or Ctrl+C to abort.

## How It Works

| Step | Page                    | Action                              |
|------|-------------------------|-------------------------------------|
| 1    | Login                   | Enters email and password           |
| 2    | Country selection       | Picks destination country           |
| 3    | Amount                  | Enters CAD amount to send           |
| 4    | Delivery method         | Selects bank deposit / wallet / cash|
| 5    | Payment method          | Selects Interac / debit / credit    |
| 6    | Receiver details        | Fills name, phone, bank info        |
| 7    | Sender details          | Fills address, city, phone, DOB     |
| 8    | Review                  | Shows summary, fills Interac email  |
| 9    | Confirm                 | Submits the transfer                |

## Troubleshooting

- **Selectors not working**: Remitly may update their UI. Run with `--headed` and inspect elements to update selectors in `automate_remitly.py`.
- **Login fails**: Check for CAPTCHA or 2FA. You may need to handle these manually.
- **Screenshots**: Every step saves a screenshot to `screenshots/` for debugging.
- **Logs**: Check `automation.log` for detailed output.

## Files

```
automate_remitly.py   # Main automation script
config_parser.py      # Parses user_data.txt
user_data.txt         # Your transfer details (edit this)
requirements.txt      # Python dependencies
```
