import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from dateutil.relativedelta import relativedelta
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from tortoise.contrib.fastapi import RegisterTortoise
from tortoise.functions import Count
from tortoise.queryset import Prefetch
from models import Category, Item, ScrapeLog
from mock import MOCK_BEST_SELLERS
from notify import send_best_seller_alert, send_empty_scrape_alert
from utils import parse_price
from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
from crawl4ai.extraction_strategy import JsonCssExtractionStrategy
from fastapi.templating import Jinja2Templates
from settings import DEBUG, BASE_URL, TORTOISE_ORM

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s"
)
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory="templates")

BASE_SELECTOR = ".a-carousel-container"

schema = {
    "name": "Amazon Bestsellers",
    "baseSelector": BASE_SELECTOR,
    "fields": [
        {"name": "category", "selector": "h2.a-carousel-heading", "type": "text"},
        {
            "name": "items",
            "selector": "li.a-carousel-card",
            "type": "nested_list",
            "fields": [
                {
                    "name": "name",
                    "selector": "[class*='p13n-sc-truncate-desktop-type2']",
                    "type": "text",
                },
                {
                    "name": "url",
                    "selector": "a[href]",
                    "type": "attribute",
                    "attribute": "href",
                },
                {
                    "name": "price",
                    "selector": ".a-color-price, .p13n-sc-price",
                    "type": "text",
                },
                {
                    "name": "asin",
                    "selector": "[data-asin]",
                    "type": "attribute",
                    "attribute": "data-asin",
                },
            ],
        },
    ],
}


scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not DEBUG:
        scheduler.add_job(main, IntervalTrigger(hours=6))
        scheduler.start()
        logger.info("Scheduler started — scrape_best_sellers runs every 6 hours")
    try:
        async with RegisterTortoise(
            app, config=TORTOISE_ORM, add_exception_handlers=True
        ):
            yield
    finally:
        if not DEBUG and scheduler.running:
            scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


async def _build_changes_data(ceiling: datetime) -> dict:
    cutoffs = {
        "week": ceiling - timedelta(weeks=1),
        "month": ceiling - relativedelta(months=1),
        "year": ceiling - relativedelta(years=1),
    }
    result = {}
    for key, cutoff in cutoffs.items():
        rows = (
            await Item.filter(created_at__gte=cutoff, created_at__lte=ceiling)
            .group_by("category_id")
            .annotate(count=Count("id"))
            .values("category__name", "count")
        )
        result[key] = sorted(
            [{"category": r["category__name"], "count": r["count"]} for r in rows],
            key=lambda x: x["count"],
            reverse=True,
        )
    return result


@app.get("/")
async def home(request: Request):
    categories = (
        await Category.all()
        .order_by("name")
        .prefetch_related(Prefetch("items", queryset=Item.all().order_by("created_at")))
    )

    last_log = (
        await ScrapeLog.filter(source=BASE_URL, status="success")
        .order_by("-scraped_at")
        .first()
    )
    first_log = (
        await ScrapeLog.filter(source=BASE_URL, status="success")
        .order_by("scraped_at")
        .first()
    )
    last_updated = last_log.scraped_at if last_log else None
    first_scraped = first_log.scraped_at if first_log else None
    ceiling = datetime.now(timezone.utc)

    current_data = []
    reign_data = []

    for cat in categories:
        items = list(cat.items)

        if items:
            latest_item = max(items, key=lambda i: i.created_at)
            current_data.append(
                {
                    "category": cat.name,
                    "name": latest_item.name,
                    "url": latest_item.url,
                    "price": (
                        float(latest_item.price)
                        if latest_item.price is not None
                        else None
                    ),
                }
            )

        for i, item in enumerate(items):
            end = items[i + 1].created_at if i + 1 < len(items) else ceiling
            reign_data.append(
                {
                    "category": cat.name,
                    "name": item.name,
                    "url": item.url,
                    "start": item.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            )
    chart_data = [entry for entry in current_data if entry["price"] is not None]
    changes_data = await _build_changes_data(ceiling)

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "chart_data": chart_data,
            "current_data": current_data,
            "reign_data": reign_data,
            "changes_data": changes_data,
            "last_updated": last_updated,
            "first_scraped": first_scraped,
        },
    )


# @app.get("/scrape")
async def main():
    logger.info("Scrape started for %s", BASE_URL)
    try:
        sellers, carousel_html = await scrape_best_sellers()

        if isinstance(sellers, dict) and "error" in sellers:
            logger.error("Crawl failed: %s", sellers["error"])
            await ScrapeLog.create(
                source=BASE_URL, status="failed", error=sellers["error"]
            )
            return sellers

        if not sellers:
            logger.warning(
                "Scrape returned no items — possible selector change or bot block"
            )
            await ScrapeLog.create(
                source=BASE_URL, status="failed", error="No items extracted"
            )
            asyncio.get_running_loop().run_in_executor(
                None, send_empty_scrape_alert, ["Amazon Best Sellers"]
            )
            return {"error": "No items extracted"}

        ranking_changes = []

        for entry in sellers:
            category, _ = await Category.get_or_create(name=entry["category"])

            new_item_data = entry["item"]

            last_scraped_item = (
                await Item.filter(category_id=category.id)
                .order_by("-created_at")
                .first()
            )

            asin_changed = (
                not last_scraped_item or last_scraped_item.asin != new_item_data["asin"]
            )

            if asin_changed:
                await Item.create(
                    category=category,
                    name=new_item_data["name"],
                    asin=new_item_data["asin"],
                    url=new_item_data["url"],
                    price=new_item_data["price"],
                )
                ranking_changes.append(entry)
                logger.info(
                    "New #1 in '%s': %s", entry["category"], new_item_data["name"]
                )
            else:
                await Item.filter(id=last_scraped_item.id).update(
                    price=new_item_data["price"]
                )

        if not ranking_changes:
            await ScrapeLog.create(
                source=BASE_URL,
                status="success",
                items_scraped=len(sellers),
                items_updated=0,
                extracted_content=carousel_html,
            )
            logger.info("Scrape complete — %d scraped, 0 ranking changes", len(sellers))
            return {"response": "No ranking changes"}

        asyncio.get_running_loop().run_in_executor(
            None, send_best_seller_alert, ranking_changes
        )
        await ScrapeLog.create(
            source=BASE_URL,
            status="success",
            items_scraped=len(sellers),
            items_updated=len(ranking_changes),
            extracted_content=carousel_html,
        )
        logger.info(
            "Scrape complete — %d scraped, %d ranking changes",
            len(sellers),
            len(ranking_changes),
        )
        return {"scraped": len(sellers), "notified": len(ranking_changes)}

    except Exception as e:
        logger.exception("Scrape failed with unexpected error: %s", e)
        await ScrapeLog.create(source=BASE_URL, status="failed", error=str(e))
        raise


async def scrape_best_sellers():
    # return MOCK_BEST_SELLERS

    browser_config = BrowserConfig(
        headless=True,
        viewport_width=1920,
        viewport_height=1080,
        headers={
            "Accept-Language": "en-US,en;q=0.9",
        },
        avoid_ads=True,
        avoid_css=True,
        text_mode=True,
    )
    crawler_config = CrawlerRunConfig(
        wait_until="networkidle",
        delay_before_return_html=2,
        page_timeout=60000,
        extraction_strategy=JsonCssExtractionStrategy(schema=schema),
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(
            "https://www.amazon.com/gp/bestsellers", config=crawler_config
        )

    if not result.success:
        return {"error": "Crawl failed"}, None

    soup = BeautifulSoup(result.html, "html.parser")
    carousel_html = "\n".join(str(el) for el in soup.select(BASE_SELECTOR))

    raw = json.loads(result.extracted_content)
    results = []

    for container in raw:
        category = container.get("category", "").replace("Best Sellers in", "").strip()
        if not category:
            continue

        for item in container.get("items", [])[:1]:
            name = item.get("name", "").strip().title()
            if not name:
                continue

            url = item.get("url")
            if url and not url.startswith("http"):
                url = BASE_URL + url

            asin = item.get("asin") or None
            price = parse_price(item.get("price", ""))

            results.append(
                {
                    "category": category,
                    "item": {"name": name, "asin": asin, "url": url, "price": price},
                }
            )

    return results, carousel_html
