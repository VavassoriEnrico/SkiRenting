from app.repositories.rental_inventory_repository import read_all

SALE_SELECT = 'id,sale_number,customer_id,location_id,customer_snapshot,total,payment_method,notes,created_by,created_at,deleted_at,items:sale_items(id,inventory_id,variant_id,quantity,unit_price,total,material_snapshot)'


def list_sales(client, location_id):
    return read_all(client, 'sales', {
        'select': SALE_SELECT, 'location_id': f'eq.{location_id}', 'order': 'created_at.desc,id', 'deleted_at': 'is.null',
    })


def confirm_sale(client, location_id, data):
    body = dict(data)
    sale_id = body.pop('sale_id')
    response = client.post('/rest/v1/rpc/skirenting_confirm_sale', json={
        'p_location_id': str(location_id), 'p_sale_id': sale_id, 'p_data': body,
    })
    response.raise_for_status()
    return response.json()


def delete_sale(client, location_id, sale_id):
    response = client.post('/rest/v1/rpc/skirenting_delete_sale', json={
        'p_location_id': str(location_id), 'p_sale_id': str(sale_id),
    })
    response.raise_for_status()


def get_sale(client, location_id, sale_id):
    response = client.get('/rest/v1/sales', params={
        'select': SALE_SELECT, 'id': f'eq.{sale_id}', 'location_id': f'eq.{location_id}', 'limit': '1',
    })
    response.raise_for_status()
    rows = response.json()
    return rows[0] if rows else None
