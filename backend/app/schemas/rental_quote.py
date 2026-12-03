from datetime import date
from decimal import Decimal
from uuid import UUID
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


LineKey = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(:[1-9][0-9]{0,3})?$')]


class PackSelection(BaseModel):
    standalone_line_keys: list[LineKey] = Field(default_factory=list, max_length=10000)

    @model_validator(mode='after')
    def validate_pack_choices(self):
        keys = self.standalone_line_keys
        if len(set(keys)) != len(keys) or any(UUID(key.split(':')[0]) not in self.inventory_ids for key in keys):
            raise ValueError('Le esclusioni dai pack devono riferirsi a righe selezionate e distinte.')
        return self


class RentalQuoteRequest(PackSelection):
    model_config = ConfigDict(extra='forbid')
    starts_on: date
    ends_on: date
    inventory_ids: list[UUID] = Field(min_length=1)
    hotel_id: UUID | None = None
    pole_quantity: int = Field(default=1, ge=1, le=1000, strict=True)

    @model_validator(mode='after')
    def validate_selection(self):
        if self.ends_on < self.starts_on:
            raise ValueError('Il rientro non può precedere la data di inizio.')
        if len(self.inventory_ids) != len(set(self.inventory_ids)):
            raise ValueError('Un esemplare non può essere selezionato due volte.')
        return self


class QuoteItem(BaseModel):
    line_key: str | None = None
    price_mode: str = 'single'
    pack_main_id: UUID | None = None
    inventory_id: UUID
    code: str
    brand: str
    model: str
    group_name: str
    daily_price: Decimal | None
    amount: Decimal | None


class QuoteHotel(BaseModel):
    id: UUID
    name: str


class QuotePromotion(BaseModel):
    id: UUID
    name: str


class RentalQuoteRead(BaseModel):
    standalone_line_keys: list[str] = Field(default_factory=list)
    promotion: QuotePromotion | None = None
    starts_on: date
    ends_on: date
    days: int
    items: list[QuoteItem]
    hotel: QuoteHotel | None
    discount_percent: Decimal
    subtotal: Decimal | None
    discount_amount: Decimal | None
    total: Decimal | None
    missing_rate_codes: list[str]
