import httpx
from fastapi import HTTPException

from app.repositories import sale_repository
from app.services.operator_service import get_authorized_location


def sales_error(error):
    if isinstance(error, httpx.HTTPStatusError):
        try:
            body = error.response.json()
        except ValueError:
            body = {}
        code = body.get('code') if isinstance(body, dict) else None
        if code in ('42P01', '42703', 'PGRST200', 'PGRST202', 'PGRST204', 'PGRST205'):
            detail = body.get('message', '')
            return HTTPException(503, f'Eseguire la versione aggiornata di 037_sales.sql nello stesso progetto Supabase usato dal backend. {detail}')
        if code == '42501' or error.response.status_code in (401, 403):
            return HTTPException(403, 'Non sei autorizzato a gestire le vendite di questa sede.')
        if code == '23505':
            return HTTPException(409, 'Questa conferma è già stata utilizzata con dati diversi. Controlla lo storico prima di iniziare una nuova vendita.')
        if code == 'P0001':
            return HTTPException(409, 'Disponibilità o prezzi modificati. Aggiorna gli articoli e controlla il riepilogo prima di confermare.')
        if code == 'P0002':
            return HTTPException(404, 'Cliente o articolo non più disponibile nella sede.')
        if code in ('22023', '23514', '23502', '23503', '22P02', '22003'):
            return HTTPException(422, 'Controlla cliente, cellulare, articoli, quantità e pagamento.')
    return HTTPException(503, 'Operazione non riuscita. Controlla lo storico o riprova la stessa conferma per evitare duplicati.')


def list_sales(client, user_id, location_id):
    get_authorized_location(client, user_id, location_id)
    try:
        return sale_repository.list_sales(client, location_id)
    except httpx.HTTPError as error:
        raise sales_error(error) from error


def confirm_sale(client, user_id, location_id, data):
    get_authorized_location(client, user_id, location_id)
    try:
        return sale_repository.confirm_sale(client, location_id, data.model_dump(mode='json'))
    except httpx.HTTPError as error:
        raise sales_error(error) from error


def delete_sale(client, user_id, location_id, sale_id):
    get_authorized_location(client, user_id, location_id)
    try:
        sale_repository.delete_sale(client, location_id, sale_id)
    except httpx.HTTPError as error:
        raise sales_error(error) from error


def get_sale(client, user_id, location_id, sale_id):
    get_authorized_location(client, user_id, location_id)
    try:
        result = sale_repository.get_sale(client, location_id, sale_id)
    except httpx.HTTPError as error:
        raise sales_error(error) from error
    if result is None:
        raise HTTPException(404, 'Vendita non trovata in questa sede.')
    return result
