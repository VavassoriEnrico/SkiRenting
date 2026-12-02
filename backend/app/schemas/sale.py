from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SaleLineCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    inventory_id: UUID
    quantity: int = Field(strict=True, ge=1, le=1000000)
    expected_unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class SaleCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    sale_id: UUID
    customer_id: UUID
    items: list[SaleLineCreate] = Field(min_length=1, max_length=100)
    payment_method: str = Field(min_length=1, max_length=100)
    expected_total: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    notes: str | None = Field(default=None, max_length=5000)

    @model_validator(mode='after')
    def unique_lines(self):
        if len({item.inventory_id for item in self.items}) != len(self.items):
            raise ValueError('Articoli duplicati: modificare la quantità.')
        return self


class SaleItemRead(BaseModel):
    id: UUID
    inventory_id: UUID
    variant_id: UUID
    quantity: int
    unit_price: Decimal
    total: Decimal
    material_snapshot: dict


class SaleRead(BaseModel):
    id: UUID
    sale_number: int
    customer_id: UUID
    location_id: UUID
    customer_snapshot: dict
    total: Decimal
    payment_method: str
    notes: str | None = None
    created_by: UUID
    created_at: datetime
    deleted_at: datetime | None = None
    items: list[SaleItemRead]
