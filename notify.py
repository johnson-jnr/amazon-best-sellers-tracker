import smtplib
import os
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GMAIL_SENDER = os.environ.get("GMAIL_SENDER")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD")
GMAIL_RECIPIENT = os.environ.get("GMAIL_RECIPIENT")


def send_best_seller_alert(updates: list[dict]):
    """
    updates: list of {"category": str, "item": {"name": str, "url": str, "price": str}}
    """
    if not updates:
        logger.info("No updates to send, skipping email")
        return

    if not all([GMAIL_SENDER, GMAIL_APP_PASSWORD, GMAIL_RECIPIENT]):
        logger.error(
            "Missing Gmail env vars: GMAIL_SENDER, GMAIL_APP_PASSWORD or GMAIL_RECIPIENT not set"
        )
        return

    logger.info(f"Preparing alert for {len(updates)} update(s)")

    rows = ""
    for entry in sorted(updates, key=lambda e: e["category"]):
        category = entry["category"]
        item = entry["item"]
        logger.debug(f"Adding row — category: {category}, item: {item['name']}")
        rows += f"""
        <tr>
            <td style="padding:8px;border:1px solid #ddd"><strong>{category}</strong></td>
            <td style="padding:8px;border:1px solid #ddd">{item["name"]}</td>
            <td style="padding:8px;border:1px solid #ddd">${f"{item['price']:,.2f}" if item["price"] is not None else "N/A"}</td>
            <td style="padding:8px;border:1px solid #ddd"><a href="{item["url"]}">View on Amazon</a></td>
        </tr>
        """

    html = f"""
    <html><body>
    <h2>Amazon Best Sellers Update</h2>
    <p>The following best seller items have changed:</p>
    <table style="border-collapse:collapse;width:100%">
        <tr style="background:#f2f2f2">
            <th style="padding:8px;border:1px solid #ddd">Category</th>
            <th style="padding:8px;border:1px solid #ddd">Item</th>
            <th style="padding:8px;border:1px solid #ddd">Price</th>
            <th style="padding:8px;border:1px solid #ddd">Link</th>
        </tr>
        {rows}
    </table>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Amazon Best Sellers Update — {len(updates)} change(s)"
    msg["From"] = GMAIL_SENDER
    msg["To"] = GMAIL_RECIPIENT
    msg.attach(MIMEText(html, "html"))

    try:
        logger.info(f"Connecting to Gmail SMTP — sending to {GMAIL_RECIPIENT}")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_SENDER, GMAIL_RECIPIENT, msg.as_string())
        logger.info("Email sent successfully")
    except smtplib.SMTPAuthenticationError:
        logger.error(
            "Gmail authentication failed — check GMAIL_SENDER and GMAIL_APP_PASSWORD"
        )
    except smtplib.SMTPException as e:
        logger.error(f"Failed to send email: {e}")


def send_empty_scrape_alert(categories: list[str]):
    """
    categories: list of category names that returned no items during scrape.
    Alerts the user that a scrape yielded nothing — possible bot block or DOM change.
    """
    if not categories:
        return

    if not all([GMAIL_SENDER, GMAIL_APP_PASSWORD, GMAIL_RECIPIENT]):
        logger.error(
            "Missing Gmail env vars: GMAIL_SENDER, GMAIL_APP_PASSWORD or GMAIL_RECIPIENT not set"
        )
        return

    logger.warning(f"Sending empty-scrape alert for {len(categories)} category/ies: {categories}")

    rows = "".join(
        f'<tr><td style="padding:8px;border:1px solid #ddd">{cat}</td></tr>'
        for cat in sorted(categories)
    )

    html = f"""
    <html><body>
    <h2>&#9888; Amazon Scrape Warning — No Items Found</h2>
    <p>
        The scraper returned <strong>0 items</strong> for the categories below.<br>
        This usually means the bot was blocked or the page DOM has changed.
    </p>
    <table style="border-collapse:collapse;width:100%">
        <tr style="background:#f2f2f2">
            <th style="padding:8px;border:1px solid #ddd;text-align:left">Affected Category</th>
        </tr>
        {rows}
    </table>
    <p style="margin-top:16px;color:#555">
        Please check the scraper logs and verify that the Amazon page structure
        still matches the expected selectors.
    </p>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Amazon Scraper Warning — {len(categories)} empty result(s)"
    msg["From"] = GMAIL_SENDER
    msg["To"] = GMAIL_RECIPIENT
    msg.attach(MIMEText(html, "html"))

    try:
        logger.info(f"Connecting to Gmail SMTP — sending empty-scrape alert to {GMAIL_RECIPIENT}")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_SENDER, GMAIL_RECIPIENT, msg.as_string())
        logger.info("Empty-scrape alert sent successfully")
    except smtplib.SMTPAuthenticationError:
        logger.error(
            "Gmail authentication failed — check GMAIL_SENDER and GMAIL_APP_PASSWORD"
        )
    except smtplib.SMTPException as e:
        logger.error(f"Failed to send empty-scrape alert: {e}")
