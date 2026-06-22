import json
import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from tortoise.contrib.fastapi import RegisterTortoise
from models import Category, Item
from mock import MOCK_BEST_SELLERS
from notify import send_best_seller_alert
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
from crawl4ai.extraction_strategy import JsonCssExtractionStrategy
from environs import Env
from fastapi.templating import Jinja2Templates

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s"
)
templates = Jinja2Templates(directory="templates")

env = Env()
env.read_env()
DEV = env.bool("DEBUG", default=False)

BASE_URL = "https://www.amazon.com"

schema = {
    "name": "Amazon Bestsellers",
    "baseSelector": ".a-carousel-container",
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
                {"name": "price", "selector": ".a-color-price", "type": "text"},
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with RegisterTortoise(
        app,
        db_url="sqlite://db.sqlite3",
        modules={"models": ["models"]},
        generate_schemas=DEV,
        add_exception_handlers=True,
    ):
        yield


app = FastAPI(lifespan=lifespan)


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request=request, name="home.html")


@app.get("/scrap")
async def main():
    sellers = await scrap_best_sellers()
    item_updates = []

    for entry in sellers:
        category, _ = await Category.get_or_create(name=entry["category"])

        new_item_data = entry["item"]

        last_scrapped_item = (
            await Item.filter(category_id=category.id).order_by("-created_at").first()
        )

        if not last_scrapped_item or last_scrapped_item.asin != new_item_data["asin"]:
            await Item.create(
                category=category,
                name=new_item_data["name"],
                asin=new_item_data["asin"],
                url=new_item_data["url"],
                price=new_item_data["price"],
            )
            item_updates.append(entry)
    if not item_updates:
        return {"response": "No updates"}
    else:
        send_best_seller_alert(item_updates)
        return {"scraped": len(sellers), "notified": len(item_updates)}


# async def latest_item(category_name: str):
#     item = await Item.filter(category__name=category_name).order_by("-created_at").first()
#     if not item:
#         return {"error": "No items found for this category"}
#     return {"category": category_name, "url": item.url}


async def scrap_best_sellers():
    # return MOCK_BEST_SELLERS

    browser_config = BrowserConfig(
        headless=True, viewport_width=1920, viewport_height=1080
    )
    crawler_config = CrawlerRunConfig(
        wait_for="css:.a-carousel-container",
        page_timeout=60000,
        extraction_strategy=JsonCssExtractionStrategy(schema=schema),
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(
            "https://www.amazon.com/gp/bestsellers", config=crawler_config
        )

    if not result.success:
        return {"error": "Crawl failed"}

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
            raw_price = item.get("price", "").strip()
            price = float(raw_price.replace("$", "").replace(",", "")) if raw_price else None

            results.append(
                {
                    "category": category,
                    "item": {"name": name, "asin": asin, "url": url, "price": price},
                }
            )

    return results
