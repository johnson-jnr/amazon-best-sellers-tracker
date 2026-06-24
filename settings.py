from environs import Env

env = Env()
env.read_env()

DEBUG = env.bool("DEBUG", default=False)

BASE_URL = "https://www.amazon.com"

RESEND_API_KEY = env.str("RESEND_API_KEY", default="")
EMAIL_SENDER = env.str("EMAIL_SENDER", default="")
EMAIL_RECIPIENT = env.str("EMAIL_RECIPIENT", default="")

TORTOISE_ORM = {
    "connections": {"default": env.str("DATABASE_URL", default="sqlite://data/db.sqlite3")},
    "apps": {
        "models": {
            "models": ["models", "aerich.models"],
            "default_connection": "default",
        }
    },
}
