from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Response
from app.api.routers.operator import CurrentUserId, SupabaseClient
from app.services.operator_service import get_authorized_location

router = APIRouter(prefix='/locations', tags=['retired-inventory'])


def act(client, user_id, location_id, item_id, kind, action):
    get_authorized_location(client, user_id, location_id)
    try:
        response = client.post('/rest/v1/rpc/skirenting_retired_inventory_action', json={
            'p_location_id': str(location_id), 'p_item_id': str(item_id), 'p_kind': kind, 'p_action': action,
        })
        response.raise_for_status()
    except httpx.HTTPError as error:
        code = None
        if isinstance(error, httpx.HTTPStatusError):
            try:
                code = error.response.json().get('code')
            except (ValueError, AttributeError):
                pass
        if code in ('42P01', '42703', 'PGRST202', 'PGRST204', 'PGRST205'):
            raise HTTPException(503, 'Eseguire 038_retired_inventory_actions.sql in Supabase.') from error
        if code == '42501':
            raise HTTPException(403, 'Sede non autorizzata.') from error
        if code == 'P0002':
            raise HTTPException(404, 'Articolo non trovato nella sede selezionata.') from error
        if code in ('22023', '55000'):
            raise HTTPException(409, 'Articolo non più dismesso o modello disabilitato. Aggiorna l’elenco.') from error
        raise HTTPException(503, 'Operazione non riuscita. Puoi riprovare senza duplicare le quantità.') from error
    return Response(status_code=204)


@router.delete('/{location_id}/retired-inventory/{kind}/{item_id}', status_code=204)
def hide(location_id: UUID, kind: Literal['rental', 'sale'], item_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return act(client, user_id, location_id, item_id, kind, 'hide')


@router.post('/{location_id}/retired-inventory/sale/{item_id}/reactivate', status_code=204)
def reactivate(location_id: UUID, item_id: UUID, user_id: CurrentUserId, client: SupabaseClient):
    return act(client, user_id, location_id, item_id, 'sale', 'reactivate')
