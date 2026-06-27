import logging
import resend
from settings import RESEND_API_KEY, EMAIL_SENDER, EMAIL_RECIPIENT

logger = logging.getLogger(__name__)

resend.api_key = RESEND_API_KEY


def send_best_seller_alert(updates: list[dict]):
    if not updates:
        logger.info("No ranking changes to notify, skipping email")
        return

    if not all([RESEND_API_KEY, EMAIL_SENDER, EMAIL_RECIPIENT]):
        logger.error("Missing env vars: RESEND_API_KEY, EMAIL_SENDER or EMAIL_RECIPIENT not set")
        return

    rows = ""
    for entry in sorted(updates, key=lambda e: e["category"]):
        category = entry["category"]
        item = entry["item"]
        rows += f"""
        <tr>
            <td style="padding:8px;border:1px solid #ddd"><strong>{category}</strong></td>
            <td style="padding:8px;border:1px solid #ddd">{item["name"]}</td>
            <td style="padding:8px;border:1px solid #ddd">{f"${item['price']:,.2f}" if item["price"] is not None else "Price not currently available"}</td>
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

    try:
        resend.Emails.send({
            "from": EMAIL_SENDER,
            "to": [EMAIL_RECIPIENT],
            "subject": f"Amazon Best Sellers Update — {len(updates)} change(s)",
            "html": html,
        })
        logger.info("Email sent successfully")
    except Exception as e:
        logger.error("Failed to send email: %s", e)


def send_empty_scrape_alert(categories: list[str]):
    if not categories:
        return

    if not all([RESEND_API_KEY, EMAIL_SENDER, EMAIL_RECIPIENT]):
        logger.error("Missing env vars: RESEND_API_KEY, EMAIL_SENDER or EMAIL_RECIPIENT not set")
        return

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
    </body></html>
    """

    try:
        resend.Emails.send({
            "from": EMAIL_SENDER,
            "to": [EMAIL_RECIPIENT],
            "subject": f"Amazon Scraper Warning — {len(categories)} empty result(s)",
            "html": html,
        })
        logger.info("Empty-scrape alert sent successfully")
    except Exception as e:
        logger.error("Failed to send empty-scrape alert: %s", e)
