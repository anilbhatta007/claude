"""
Remitly.ca Automation Script
Automates the money transfer flow on remitly.ca using Playwright.

Usage:
    python automate_remitly.py                    # headless mode
    python automate_remitly.py --headed           # visible browser
    python automate_remitly.py --data mydata.txt  # custom data file

The script walks through ~8-10 pages:
    1. Login
    2. Select destination country
    3. Enter send amount
    4. Choose delivery method
    5. Choose payment method (Interac)
    6. Enter/select receiver
    7. Enter sender details
    8. Review transfer
    9. Confirm / Interac redirect
"""

import argparse
import logging
import os
import sys
import time

from playwright.sync_api import sync_playwright, Page, expect

from config_parser import load_user_data

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("automation.log", mode="w"),
    ],
)
log = logging.getLogger(__name__)

BASE_URL = "https://www.remitly.com/ca/en/canada"
LOGIN_URL = "https://www.remitly.com/signin"

SCREENSHOT_DIR = "screenshots"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def screenshot(page: Page, name: str):
    """Save a timestamped screenshot for debugging."""
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    path = os.path.join(SCREENSHOT_DIR, f"{name}.png")
    page.screenshot(path=path, full_page=True)
    log.info(f"Screenshot saved: {path}")


def safe_click(page: Page, selector: str, timeout: int = 15000):
    """Wait for an element to be visible then click it."""
    page.wait_for_selector(selector, state="visible", timeout=timeout)
    page.click(selector)


def safe_fill(page: Page, selector: str, value: str, timeout: int = 15000):
    """Wait for an input to be visible, clear it, and type the value."""
    page.wait_for_selector(selector, state="visible", timeout=timeout)
    page.fill(selector, value)


def wait_for_navigation(page: Page, timeout: int = 30000):
    """Wait until the page finishes loading."""
    page.wait_for_load_state("networkidle", timeout=timeout)


# ---------------------------------------------------------------------------
# Step functions — each handles one page/stage of the Remitly flow.
# Selectors may need adjustment if Remitly updates their UI.
# The script uses a mix of data-testid, aria, and CSS selectors.
# ---------------------------------------------------------------------------


def step_login(page: Page, data: dict):
    """Step 1: Navigate to Remitly and log in."""
    log.info("Step 1: Logging in...")
    page.goto(LOGIN_URL, wait_until="domcontentloaded")
    wait_for_navigation(page)

    # Email field
    email_sel = 'input[name="email"], input[type="email"], #email'
    safe_fill(page, email_sel, data["email"])

    # Password field
    pw_sel = 'input[name="password"], input[type="password"], #password'
    safe_fill(page, pw_sel, data["password"])

    # Submit
    submit_sel = 'button[type="submit"], button[data-testid="login-submit"]'
    safe_click(page, submit_sel)

    # Wait for post-login navigation
    page.wait_for_url("**/home**", timeout=30000)
    wait_for_navigation(page)
    screenshot(page, "01_logged_in")
    log.info("Login successful.")


def step_select_country(page: Page, data: dict):
    """Step 2: Select the destination country for the transfer."""
    log.info(f"Step 2: Selecting country — {data['send_to_country']}...")

    # Click 'Send Money' or start new transfer if not already on the page
    try:
        send_btn = 'a[href*="send"], button:has-text("Send now"), button:has-text("Send money"), [data-testid="send-money"]'
        safe_click(page, send_btn, timeout=10000)
        wait_for_navigation(page)
    except Exception:
        log.info("Already on transfer page or button not found, continuing...")

    # Country selector — Remitly often shows a dropdown or a search field
    country = data["send_to_country"]
    try:
        # Try clicking the country dropdown/search
        country_input = 'input[placeholder*="country" i], input[aria-label*="country" i], [data-testid="country-selector"] input'
        safe_fill(page, country_input, country, timeout=10000)
        time.sleep(1)
        # Click the matching option
        option_sel = f'li:has-text("{country}"), [role="option"]:has-text("{country}"), div[class*="option"]:has-text("{country}")'
        safe_click(page, option_sel, timeout=10000)
    except Exception:
        # Fallback: click directly on a country link/button
        log.info("Trying direct country link...")
        safe_click(page, f'a:has-text("{country}"), button:has-text("{country}")', timeout=10000)

    wait_for_navigation(page)
    screenshot(page, "02_country_selected")
    log.info(f"Country selected: {country}")


def step_enter_amount(page: Page, data: dict):
    """Step 3: Enter the amount to send."""
    log.info(f"Step 3: Entering amount — {data['amount_to_send']} CAD...")

    amount_sel = 'input[data-testid="send-amount"], input[name="amount"], input[id*="amount" i], input[aria-label*="send" i]'
    safe_fill(page, amount_sel, data["amount_to_send"])

    # Small pause to let the exchange rate calculate
    time.sleep(2)
    screenshot(page, "03_amount_entered")

    # Click continue/next
    continue_sel = 'button:has-text("Continue"), button:has-text("Next"), button[data-testid="continue"], button[type="submit"]'
    safe_click(page, continue_sel)
    wait_for_navigation(page)
    log.info("Amount entered.")


def step_select_delivery_method(page: Page, data: dict):
    """Step 4: Choose how the recipient gets the money."""
    log.info(f"Step 4: Selecting delivery method — {data['delivery_method']}...")

    method_map = {
        "bank_deposit": ["Bank Deposit", "Bank deposit", "Bank Account"],
        "mobile_wallet": ["Mobile Wallet", "Mobile wallet", "Wallet"],
        "cash_pickup": ["Cash Pickup", "Cash pickup"],
    }
    method = data.get("delivery_method", "bank_deposit")
    labels = method_map.get(method, [method])

    for label in labels:
        try:
            sel = f'label:has-text("{label}"), button:has-text("{label}"), div[role="radio"]:has-text("{label}"), [data-testid*="delivery"]:has-text("{label}")'
            safe_click(page, sel, timeout=8000)
            break
        except Exception:
            continue

    time.sleep(1)
    screenshot(page, "04_delivery_method")

    # Continue
    try:
        continue_sel = 'button:has-text("Continue"), button:has-text("Next"), button[type="submit"]'
        safe_click(page, continue_sel, timeout=8000)
        wait_for_navigation(page)
    except Exception:
        log.info("No separate continue button for delivery method, moving on...")

    log.info("Delivery method selected.")


def step_select_payment_method(page: Page, data: dict):
    """Step 5: Choose Interac or another payment method."""
    log.info(f"Step 5: Selecting payment method — {data['payment_method']}...")

    method_map = {
        "interac": ["Interac", "Interac e-Transfer", "interac"],
        "debit_card": ["Debit Card", "Debit card", "debit"],
        "credit_card": ["Credit Card", "Credit card", "credit"],
    }
    method = data.get("payment_method", "interac")
    labels = method_map.get(method, [method])

    for label in labels:
        try:
            sel = f'label:has-text("{label}"), button:has-text("{label}"), div[role="radio"]:has-text("{label}"), [data-testid*="payment"]:has-text("{label}")'
            safe_click(page, sel, timeout=8000)
            break
        except Exception:
            continue

    time.sleep(1)
    screenshot(page, "05_payment_method")

    try:
        continue_sel = 'button:has-text("Continue"), button:has-text("Next"), button[type="submit"]'
        safe_click(page, continue_sel, timeout=8000)
        wait_for_navigation(page)
    except Exception:
        log.info("No separate continue button for payment, moving on...")

    log.info("Payment method selected.")


def step_enter_receiver(page: Page, data: dict):
    """Step 6: Fill in receiver details (or select existing)."""
    log.info("Step 6: Entering receiver details...")

    # Try adding a new recipient if the option exists
    try:
        add_sel = 'button:has-text("Add"), button:has-text("New recipient"), a:has-text("Add")'
        safe_click(page, add_sel, timeout=8000)
        wait_for_navigation(page)
    except Exception:
        log.info("No 'Add recipient' button, filling form directly...")

    fields = {
        'input[name="firstName"], input[data-testid="receiver-first-name"], input[aria-label*="First" i]': data.get("receiver_first_name", ""),
        'input[name="lastName"], input[data-testid="receiver-last-name"], input[aria-label*="Last" i]': data.get("receiver_last_name", ""),
        'input[name="phone"], input[data-testid="receiver-phone"], input[aria-label*="phone" i], input[type="tel"]': data.get("receiver_phone", ""),
    }

    for selector, value in fields.items():
        if value:
            try:
                safe_fill(page, selector, value, timeout=8000)
            except Exception:
                log.warning(f"Could not fill selector: {selector}")

    # Bank details (if bank deposit)
    if data.get("delivery_method") == "bank_deposit":
        bank_fields = {
            'input[name="accountNumber"], input[data-testid*="account"], input[aria-label*="account" i]': data.get("receiver_account_number", ""),
            'input[name="bankCode"], input[name="ifsc"], input[data-testid*="bank-code"], input[aria-label*="IFSC" i], input[aria-label*="routing" i]': data.get("receiver_bank_code", ""),
        }
        for selector, value in bank_fields.items():
            if value:
                try:
                    safe_fill(page, selector, value, timeout=8000)
                except Exception:
                    log.warning(f"Could not fill bank selector: {selector}")

    screenshot(page, "06_receiver_details")

    continue_sel = 'button:has-text("Continue"), button:has-text("Next"), button:has-text("Save"), button[type="submit"]'
    safe_click(page, continue_sel)
    wait_for_navigation(page)
    log.info("Receiver details entered.")


def step_enter_sender(page: Page, data: dict):
    """Step 7: Fill in sender details (address, phone, DOB)."""
    log.info("Step 7: Entering sender details...")

    fields = {
        'input[name="firstName"], input[data-testid="sender-first-name"], input[aria-label*="First" i]': data.get("sender_first_name", ""),
        'input[name="lastName"], input[data-testid="sender-last-name"], input[aria-label*="Last" i]': data.get("sender_last_name", ""),
        'input[name="address"], input[name="streetAddress"], input[data-testid*="address"], input[aria-label*="address" i], input[aria-label*="Address" i]': data.get("sender_address", ""),
        'input[name="city"], input[data-testid*="city"], input[aria-label*="city" i], input[aria-label*="City" i]': data.get("sender_city", ""),
        'input[name="postalCode"], input[name="zipCode"], input[data-testid*="postal"], input[aria-label*="postal" i]': data.get("sender_postal_code", ""),
        'input[name="phone"], input[type="tel"], input[data-testid*="phone"]': data.get("sender_phone", ""),
        'input[name="dateOfBirth"], input[data-testid*="dob"], input[aria-label*="birth" i]': data.get("sender_date_of_birth", ""),
    }

    for selector, value in fields.items():
        if value:
            try:
                safe_fill(page, selector, value, timeout=8000)
            except Exception:
                log.warning(f"Could not fill sender field: {selector}")

    # Province/state dropdown
    province = data.get("sender_province", "")
    if province:
        try:
            prov_sel = 'select[name="state"], select[name="province"], select[data-testid*="province"]'
            page.select_option(prov_sel, label=province)
        except Exception:
            try:
                safe_fill(page, 'input[name="state"], input[name="province"]', province, timeout=5000)
            except Exception:
                log.warning("Could not fill province field.")

    screenshot(page, "07_sender_details")

    continue_sel = 'button:has-text("Continue"), button:has-text("Next"), button[type="submit"]'
    safe_click(page, continue_sel)
    wait_for_navigation(page)
    log.info("Sender details entered.")


def step_review_transfer(page: Page, data: dict):
    """Step 8: Review the transfer summary."""
    log.info("Step 8: Reviewing transfer...")
    wait_for_navigation(page)
    screenshot(page, "08_review")

    # If Interac, there may be an email field on the review/confirm page
    interac_email = data.get("interac_email", "")
    if interac_email:
        try:
            email_sel = 'input[name="interacEmail"], input[data-testid*="interac"], input[aria-label*="e-Transfer" i], input[aria-label*="Interac" i], input[type="email"]'
            safe_fill(page, email_sel, interac_email, timeout=8000)
        except Exception:
            log.info("No Interac email field on review page (may appear later).")

    screenshot(page, "08_review_filled")
    log.info("Review page captured. Check screenshot before confirming.")


def step_confirm(page: Page, data: dict):
    """Step 9: Confirm / submit the transfer."""
    log.info("Step 9: Confirming transfer...")

    confirm_sel = 'button:has-text("Confirm"), button:has-text("Submit"), button:has-text("Send"), button[data-testid="confirm"]'
    safe_click(page, confirm_sel)
    wait_for_navigation(page)
    screenshot(page, "09_confirmed")
    log.info("Transfer confirmed (or redirected to Interac). Check screenshot.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run(data: dict, headed: bool = False):
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=not headed,
            slow_mo=500,  # slight delay so pages render properly
        )
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        try:
            step_login(page, data)
            step_select_country(page, data)
            step_enter_amount(page, data)
            step_select_delivery_method(page, data)
            step_select_payment_method(page, data)
            step_enter_receiver(page, data)
            step_enter_sender(page, data)
            step_review_transfer(page, data)

            # Pause before final confirm so user can review
            log.info("="*60)
            log.info("PAUSED before final confirm.")
            log.info("Review screenshots in the 'screenshots/' folder.")
            log.info("Press ENTER to confirm the transfer, or Ctrl+C to abort.")
            log.info("="*60)
            input()

            step_confirm(page, data)
        except KeyboardInterrupt:
            log.info("Aborted by user.")
            screenshot(page, "aborted")
        except Exception as e:
            log.error(f"Error during automation: {e}")
            screenshot(page, "error")
            raise
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description="Automate Remitly.ca transfers")
    parser.add_argument("--headed", action="store_true", help="Run with visible browser window")
    parser.add_argument("--data", default="user_data.txt", help="Path to user data file")
    args = parser.parse_args()

    data = load_user_data(args.data)

    # Validate required fields
    required = ["email", "password", "send_to_country", "amount_to_send"]
    missing = [f for f in required if f not in data or not data[f]]
    if missing:
        log.error(f"Missing required fields in data file: {', '.join(missing)}")
        sys.exit(1)

    log.info(f"Loaded {len(data)} fields from {args.data}")
    run(data, headed=args.headed)


if __name__ == "__main__":
    main()
