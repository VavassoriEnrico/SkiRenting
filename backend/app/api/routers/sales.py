from uuid import UUID

from fastapi import APIRouter, Response

from app.api.routers.operator import CurrentUserId, SupabaseClient
from app.schemas.sale import SaleCreate, SaleRead
from app.services import sale_service

router = APIRouter(prefix='/locations', tags=['sales'])


@router.get('/{location_id}/sales', response_model=list[SaleRead])
def list_sales(location_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return sale_service.list_sales(client, user_id, location_id)


@router.post('/{location_id}/sales', response_model=SaleRead, status_code=201)
def confirm_sale(location_id: UUID, data: SaleCreate, user_id: CurrentUserId, client: SupabaseClient):
    return sale_service.confirm_sale(client, user_id, location_id, data)


@router.delete('/{location_id}/sales/{sale_id}', status_code=204)
def delete_sale(location_id: UUID, sale_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    sale_service.delete_sale(client, user_id, location_id, sale_id)
    return Response(status_code=204)


@router.get('/{location_id}/sales/{sale_id}', response_model=SaleRead)
def read_sale(location_id: UUID, sale_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return sale_service.get_sale(client, user_id, location_id, sale_id)
