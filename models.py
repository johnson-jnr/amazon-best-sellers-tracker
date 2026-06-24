from tortoise import fields, models


class Category(models.Model):
    id = fields.IntField(primary_key=True)
    name = fields.CharField(max_length=255, unique=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    items: fields.ReverseRelation["Item"]

    class Meta:
        table = "category"


class Item(models.Model):
    id = fields.IntField(primary_key=True)
    category = fields.ForeignKeyField(
        "models.Category", related_name="items", on_delete=fields.CASCADE
    )
    name = fields.CharField(max_length=255)
    asin = fields.CharField(max_length=10, null=True)
    url = fields.TextField(null=True)
    price = fields.DecimalField(max_digits=10, decimal_places=2, null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "item"


class ScrapeLog(models.Model):
    id = fields.IntField(primary_key=True)
    source = fields.CharField(max_length=255)
    scraped_at = fields.DatetimeField(auto_now_add=True)
    status = fields.CharField(max_length=20)  # "success" or "failed"
    items_scraped = fields.IntField(default=0)
    items_updated = fields.IntField(default=0)
    error = fields.TextField(null=True)
    extracted_content = fields.TextField(null=True)

    class Meta:
        table = "scrape_log"


# Category_Pydantic = pydantic_model_creator(Category, name="Category")
# CategoryIn_Pydantic = pydantic_model_creator(Category, name="CategoryIn", exclude_readonly=True)

# Item_Pydantic = pydantic_model_creator(Item, name="Item")
# ItemIn_Pydantic = pydantic_model_creator(Item, name="ItemIn", exclude_readonly=True)
