from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, HTTPException

from app.api.routers.operator import CurrentUserId, SupabaseClient
from app.schemas.rental_booking import RentalBookingCreate, RentalBookingRead, RentalPaymentCreate
from app.services.rental_booking_service import confirm_booking, register_payment
from app.schemas.rental_history import HistoryBookingDetails, HistoryBookingRead, TodayReturnsRead, RentalReturnCreate
from app.services.rental_history_service import read_history, read_today_returns, register_return, delete_booking, read_report

from app.schemas.rental_exchange import RentalExchangeCreate, RentalExchangeRead
from app.services import rental_exchange_service

router = APIRouter(prefix='/locations', tags=['rental-bookings'])


@router.delete('/{location_id}/rental-bookings/{booking_id}', status_code=204)
def remove_booking(location_id: UUID, booking_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    delete_booking(client, user_id, location_id, booking_id)
    return Response(status_code=204)


@router.post('/{location_id}/rental-bookings/{booking_id}/payments', response_model=HistoryBookingDetails)
def add_payment(location_id: UUID, booking_id: UUID, data: RentalPaymentCreate, user_id: CurrentUserId, client: SupabaseClient):
    return register_payment(client, user_id, location_id, booking_id, data)


@router.post('/{location_id}/rental-returns', response_model=HistoryBookingDetails)
def return_item(location_id: UUID, data: RentalReturnCreate, user_id: CurrentUserId, client: SupabaseClient):
    return register_return(client, user_id, location_id, data)


@router.get('/{location_id}/rental-returns', response_model=TodayReturnsRead)
def today_returns(location_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return read_today_returns(client, user_id, location_id)


@router.get('/{location_id}/rental-bookings', response_model=list[HistoryBookingRead])
def list_bookings(
    location_id: UUID, user_id: CurrentUserId, client: SupabaseClient,
    scope: Literal['history', 'all'] = 'all',
    include_legacy: bool = False,
):
    return read_history(client, user_id, location_id, history_only=scope == 'history', include_legacy=include_legacy)


@router.get('/{location_id}/rental-bookings/{booking_id}', response_model=HistoryBookingDetails)
def booking_details(location_id: UUID, booking_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return read_history(client, user_id, location_id, history_only=False, booking_id=booking_id)


@router.post('/{location_id}/rental-bookings', response_model=RentalBookingRead, status_code=201)
def create_booking(
    location_id: UUID, data: RentalBookingCreate, user_id: CurrentUserId, client: SupabaseClient,
):
    return confirm_booking(client, user_id, location_id, data)


@router.get('/{location_id}/rental-report', response_model=list[HistoryBookingDetails])
def rental_report(location_id: UUID, user_id: CurrentUserId, client: SupabaseClient,
                  view: Literal['all','current','history']='all',
                  rental_kind: Literal['all','daily','seasonal']='all', season_id: UUID | None=None,
                  from_date: date | None=None, to_date: date | None=None):
    if (from_date is None)!=(to_date is None) or (from_date and to_date<from_date):
        raise HTTPException(422,'Indica un periodo completo con data finale non precedente a quella iniziale.')
    if season_id and rental_kind!='seasonal':
        raise HTTPException(422,'La stagione è ammessa solo per il riepilogo stagionale.')
    return read_report(client,user_id,location_id,view,rental_kind,season_id,from_date,to_date)


from app.schemas.rental_extension import ExtensionQuoteRequest, ExtensionConfirmRequest, ExtensionQuoteRead
from app.services import rental_extension_service


@router.post('/{location_id}/rental-bookings/{booking_id}/extension-quote', response_model=ExtensionQuoteRead)
def extension_quote(location_id: UUID, booking_id: UUID, data: ExtensionQuoteRequest, user_id: CurrentUserId, client: SupabaseClient):
    return rental_extension_service.quote(client,user_id,location_id,booking_id,data)


@router.post('/{location_id}/rental-bookings/{booking_id}/extensions', response_model=HistoryBookingDetails)
def confirm_extension(location_id: UUID, booking_id: UUID, data: ExtensionConfirmRequest, user_id: CurrentUserId, client: SupabaseClient):
    return rental_extension_service.confirm(client,user_id,location_id,booking_id,data)


@router.get('/{location_id}/rental-bookings/{booking_id}/exchanges', response_model=list[RentalExchangeRead])
def list_item_exchanges(location_id: UUID, booking_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return rental_exchange_service.list_exchanges(client,user_id,location_id,booking_id)


@router.post('/{location_id}/rental-bookings/{booking_id}/items/{item_id}/exchange', response_model=HistoryBookingDetails)
def exchange_item(location_id: UUID, booking_id: UUID, item_id: UUID, data: RentalExchangeCreate, user_id: CurrentUserId, client: SupabaseClient):
    return rental_exchange_service.exchange(client,user_id,location_id,booking_id,item_id,data)
