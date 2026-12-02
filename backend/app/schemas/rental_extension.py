from datetime import date
from decimal import Decimal
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExtensionQuoteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ends_on: date


class ExtensionConfirmRequest(ExtensionQuoteRequest):
    request_id: UUID
    previous_ends_on: date
    quote_hash: str = Field(pattern=r'^[0-9a-f]{32}$')

    @model_validator(mode='after')
    def later_end(self):
        if self.ends_on <= self.previous_ends_on:
            raise ValueError('La nuova data deve essere successiva alla precedente.')
        return self


class ExtensionQuoteItem(BaseModel):
    id: UUID
    code: str
    brand: str
    model: str
    price_mode: Literal['single','pack','included']
    pack_main_id: UUID | None
    old_daily_price: Decimal | None
    daily_price: Decimal
    old_amount: Decimal
    amount: Decimal


class ExtensionQuoteRead(BaseModel):
    booking_id: UUID
    starts_on: date
    previous_ends_on: date
    ends_on: date
    previous_days: int
    days: int
    previous_total: Decimal
    subtotal: Decimal
    discount_percent: Decimal
    discount_note: str | None
    total: Decimal
    difference: Decimal
    paid_amount: Decimal
    balance: Decimal
    quote_hash: str
    items: list[ExtensionQuoteItem]
