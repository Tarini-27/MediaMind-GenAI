"""The one MediaMind server: Role 2's workspace routes (uploads, processing, library, evidence, memory)
plus the agents (chat, approvals, notebook), health and metrics."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from mediamind.agents import storage
from mediamind.api import ask, health, library as workspace
from mediamind.agents.graph import get_graph, close_graph
from mediamind.library.library_service import LibraryError

@asynccontextmanager
async def lifespan(application):
    storage.init();get_graph()
    try:
        async with workspace.media_workers():yield
    finally:close_graph()

api=FastAPI(title='MediaMind',version='0.4',lifespan=lifespan)

@api.middleware('http')
async def local_controls(request:Request,call_next):
    host=request.url.hostname
    if host not in {'localhost','127.0.0.1','testserver','api'}:
        return JSONResponse({'error':'Local workspace only.'},403)
    origin=request.headers.get('origin')
    if origin and origin!=str(request.base_url).rstrip('/'):
        return JSONResponse({'error':'Cross-origin requests are not allowed.'},403)
    if request.method in ('POST','PUT','DELETE') and request.headers.get('x-app-request')!='1':
        return JSONResponse({'error':'Missing application request header.'},403)
    # POST bodies are small JSON and bounded before parsing; media PUTs stream to disk unbuffered and uncapped.
    if request.method=='POST':
        size=0;body=bytearray()
        async for chunk in request.stream():
            size+=len(chunk)
            if size>22*1024*1024:return JSONResponse({'error':'Request too large.'},413)
            body.extend(chunk)
        if size and 'application/json' not in request.headers.get('content-type',''):return JSONResponse({'error':'Expected JSON.'},415)
        request._body=bytes(body)
    response=await call_next(request)
    response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
    return response

@api.exception_handler(ValueError)
async def bad_request(request,exc):return JSONResponse({'error':str(exc)[:500]},400)

api.add_exception_handler(LibraryError,workspace.library_error)
api.include_router(workspace.router)
api.include_router(health.router)
api.include_router(ask.router)
