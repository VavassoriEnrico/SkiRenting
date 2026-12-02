from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from app.schemas.rental_history import HistoryItemRead


class RentalExchangeCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    old_inventory_id: UUID
    new_inventory_id: UUID


class RentalExchangeRead(BaseModel):
    id: UUID
    booking_item_id: UUID
    old_inventory_id: UUID
    new_inventory_id: UUID
    created_at: datetime
    previous_item: HistoryItemRead
    replacement_item: HistoryItemRead
