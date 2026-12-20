"""Parameterized CRUD shared by all legacy resource URLs."""
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import delete, insert, select
from api.rendering import table_result
from api.resources import RESOURCES


def column_value(table, name, value):
    if name not in table.c:
        raise HTTPException(422, 'Unknown column')
    column = table.c[name]
    kind = column.type.python_type
    try:
        if kind is bool:
            if value.lower() not in ('true', 'false', '0', '1'):
                raise ValueError()
            converted = value.lower() in ('true', '1')
        elif kind in (date, datetime):
            converted = kind.fromisoformat(value)
        else:
            converted = kind(value)
    except (ValueError, TypeError, OverflowError):
        raise HTTPException(422, 'Invalid value for column') from None
    return column == converted


def make_handlers(resource):
    table = resource.table
    schema = resource.schema

    async def get_data(request: Request, isImage: bool,
                       limit: int = Query(100, ge=1, le=1000),
                       offset: int = Query(0, ge=0, le=1000000)):
        async with request.app.state.engine.connect() as connection:
            rows = (await connection.execute(select(table).order_by(table.c.id).limit(limit).offset(offset))).all()
        return await table_result(rows, list(table.c.keys()), isImage)

    async def get_headers():
        return list(table.c.keys())

    async def get_filtered(request: Request, name_elem: str, value_elem: str, isImage: bool,
                           limit: int = Query(100, ge=1, le=1000),
                           offset: int = Query(0, ge=0, le=1000000)):
        condition = column_value(table, name_elem, value_elem)
        async with request.app.state.engine.connect() as connection:
            rows = (await connection.execute(select(table).where(condition).order_by(table.c.id)
                                             .limit(limit).offset(offset))).all()
        return await table_result(rows, list(table.c.keys()), isImage)

    async def create(request: Request, payload):
        values = {resource.rename.get(key, key): value for key, value in payload.model_dump().items()}
        if table.name == 'user_dev':
            for flag, fk in [('isRelay', 'Warning Relay_id'), ('isValve', 'Warning valve_id')]:
                if values[flag] and values[fk] is None:
                    raise HTTPException(422, f'{fk} is required when activated')
        parent_values = {key: value for key, value in values.items() if key in table.c}
        async with request.app.state.engine.begin() as connection:
            result = await connection.execute(insert(table).values(parent_values))
            row_id = result.inserted_primary_key[0]
            if resource.link is not None:
                link_values = {key: value for key, value in values.items() if key in resource.link.c}
                link_values[resource.link_fk] = row_id
                await connection.execute(insert(resource.link).values(link_values))
        return {'success': True, 'isSuccess': True, 'code': 201, 'id': row_id}

    create.__annotations__['payload'] = schema

    async def remove(request: Request, name_elem: str, value_elem: str):
        if name_elem != 'id':
            raise HTTPException(422, 'Deletion is allowed only by primary key id')
        condition = column_value(table, name_elem, value_elem)
        async with request.app.state.engine.begin() as connection:
            rows = (await connection.execute(select(table).where(condition).with_for_update())).all()
            if not rows:
                raise HTTPException(404, 'Row not found')
            if resource.link is not None:
                await connection.execute(delete(resource.link).where(resource.link.c[resource.link_fk] == rows[0].id))
            await connection.execute(delete(table).where(condition))
        return [list(row) for row in rows]

    return get_data, get_headers, get_filtered, create, remove


def get_main_router(authorize):
    router = APIRouter(dependencies=[Depends(authorize)])
    for slug, resource in RESOURCES.items():
        handlers = make_handlers(resource)
        suffixes = ['get_data/{isImage}', 'get_headers',
                    resource.filter_action + '/{name_elem}/{value_elem}/{isImage}',
                    'send_data', 'delete_by_element/{name_elem}/{value_elem}']
        for action, handler, suffix in zip(['GET', 'GET', 'GET', 'POST', 'DELETE'], handlers, suffixes):
            router.add_api_route(f'/tables/{slug}/{suffix}', handler, methods=[action],
                                 status_code=201 if action == 'POST' else 200,
                                 name=f'{slug}_{handler.__name__}', tags=[slug])

    @router.get('/custom/tables', tags=['metadata'])
    async def tables():
        from models import metadata_obj
        return sorted(metadata_obj.tables)

    @router.get('/custom/table/{table_name}/schema', tags=['metadata'])
    async def table_schema(table_name: str):
        from models import metadata_obj
        if table_name not in metadata_obj.tables:
            raise HTTPException(404, 'Table not found')
        return [{'name': c.name, 'type': str(c.type), 'nullable': c.nullable,
                 'primary_key': c.primary_key} for c in metadata_obj.tables[table_name].c]

    @router.post('/custom/query', tags=['metadata'], status_code=410)
    async def custom_query():
        raise HTTPException(410, 'Arbitrary SQL is disabled; use typed table endpoints')

    return router
