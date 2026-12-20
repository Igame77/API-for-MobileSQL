"""Application factory; importing the module does not open database connections."""
from contextlib import asynccontextmanager
import logging
import secrets
from fastapi import FastAPI, HTTPException, Request, Security
from fastapi.openapi.utils import get_openapi
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import APIKeyHeader
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from api import get_main_router
from config import Settings

logger = logging.getLogger('mobilesql')
key_header = APIKeyHeader(name='X-API-Key', auto_error=False)


def create_app(settings: Settings | None = None, engine=None):
    settings = settings or Settings.from_env()
    engine = engine if engine is not None else create_async_engine(
        settings.database_url, pool_pre_ping=True, pool_recycle=1800,
        pool_size=5, max_overflow=5, pool_timeout=10,
        connect_args={'connect_timeout': 10}, hide_parameters=True)

    @asynccontextmanager
    async def lifespan(application):
        yield
        await engine.dispose()

    application = FastAPI(title='MobileSQL API', version='2.0.0', lifespan=lifespan,
                          docs_url=None, redoc_url=None, openapi_url=None)
    application.state.engine = engine

    async def authorize(request: Request, key: str | None = Security(key_header)):
        candidate = key.encode('utf-8') if key is not None else b''
        if not secrets.compare_digest(candidate, settings.api_key.encode('ascii')):
            raise HTTPException(401, 'Missing or invalid API key')

    @application.middleware('http')
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response

    @application.exception_handler(IntegrityError)
    async def integrity_error(request, exc):
        return JSONResponse(status_code=409, content={'detail': 'Conflict: duplicate value or invalid referenced record'})

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        logger.error('Database operation failed: %s', type(exc).__name__)
        return JSONResponse(status_code=503, content={'detail': 'Database operation unavailable'})

    @application.exception_handler(Exception)
    async def unexpected_error(request, exc):
        logger.error('Unexpected request error: %s', type(exc).__name__)
        return JSONResponse(status_code=500, content={'detail': 'Internal server error'})

    @application.get('/health', tags=['health'])
    async def health():
        return {'status': 'ok'}

    @application.get('/ready', tags=['health'], dependencies=[Security(authorize)])
    async def ready():
        async with engine.connect() as connection:
            await connection.execute(text('SELECT 1'))
        return {'status': 'ready'}

    application.include_router(get_main_router(authorize))

    if settings.docs_enabled:
        @application.get('/docs', include_in_schema=False)
        async def docs():
            # The API key is kept in memory only, never placed in URLs or browser storage.
            return HTMLResponse('''<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<title>MobileSQL API</title></head><body>
<form id="login"><label>API key: <input id="key" type="password" autocomplete="off" required></label>
<button type="submit">Open API documentation</button><span id="error"></span></form>
<div id="swagger-ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
document.getElementById('login').onsubmit = async function(event) {
  event.preventDefault();
  const key = document.getElementById('key').value;
  const response = await fetch('/openapi.json', {headers: {'X-API-Key': key}});
  if (!response.ok) { document.getElementById('error').textContent = ' Invalid API key'; return; }
  const spec = await response.json();
  document.getElementById('key').value = '';
  document.getElementById('login').hidden = true;
  const ui = SwaggerUIBundle({spec: spec, dom_id: '#swagger-ui',
    requestInterceptor: request => { request.headers['X-API-Key'] = key; return request; }});
  ui.preauthorizeApiKey('APIKeyHeader', key);
};
</script></body></html>''')

        @application.get('/openapi.json', include_in_schema=False, dependencies=[Security(authorize)])
        async def openapi():
            return get_openapi(title=application.title, version=application.version, routes=application.routes)

    return application
