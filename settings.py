from environs import Env

env = Env()
env.read_env()

DEBUG = env.bool("DEBUG", default=False)

BASE_URL = "https://www.amazon.com"

TORTOISE_ORM = {
    "connections": {"default": env.str("DATABASE_URL", default="sqlite://data/db.sqlite3")},
    "apps": {
        "models": {
            "models": ["models", "aerich.models"],
            "default_connection": "default",
        }
    },
}
