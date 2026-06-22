from contextlib import asynccontextmanager
import logging
from crawl4ai import AsyncWebCrawler
from environs import Env
from fastapi import FastAPI
from tortoise.contrib.fastapi import RegisterTortoise

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")

env = Env()
env.read_env()
DEV = env.bool("DEBUG", default=False)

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
def home():
    return { "response": "Welcome" }

@app.get("/example")
async def get_bestsellers():
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url="https://www.example.com",
        )
    return {"markdown": result.markdown}
