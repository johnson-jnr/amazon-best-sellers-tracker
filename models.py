from tortoise import fields, models
from tortoise.contrib.pydantic import pydantic_model_creator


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
    currency = fields.CharField(max_length=10, null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "item"


# Category_Pydantic = pydantic_model_creator(Category, name="Category")
# CategoryIn_Pydantic = pydantic_model_creator(Category, name="CategoryIn", exclude_readonly=True)

# Item_Pydantic = pydantic_model_creator(Item, name="Item")
# ItemIn_Pydantic = pydantic_model_creator(Item, name="ItemIn", exclude_readonly=True)
