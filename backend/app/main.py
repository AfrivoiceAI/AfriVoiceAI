from pathlib import Path
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from app.core.config import settings
from app.db.mongo import ensure_indexes,ping
from app.api.routes import auth,generations,feedback
logger = logging.getLogger(__name__)
Path('uploads').mkdir(exist_ok=True)
limiter=Limiter(key_func=get_remote_address,default_limits=[])
app=FastAPI(title=settings.app_name,version='0.1.0')
app.state.limiter=limiter
def rate_limit_handler(request:Request,exc:RateLimitExceeded):
    return JSONResponse(status_code=429,content={'detail':'Too many requests. Please slow down.'})
app.add_exception_handler(RateLimitExceeded,rate_limit_handler)
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins_list,allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
app.mount('/media',StaticFiles(directory='uploads'),name='media')
app.include_router(auth.router,prefix=settings.api_prefix); app.include_router(generations.router,prefix=settings.api_prefix); app.include_router(feedback.router,prefix=settings.api_prefix)
@app.on_event('startup')
def startup():
    try:
        ensure_indexes()
    except PyMongoError as exc:
        logger.error("MongoDB is unavailable during startup; database-backed requests will fail", exc_info=exc)
@app.get('/health')
def health():
    try: ping(); return {'status':'ok','database':'connected'}
    except Exception: return {'status':'degraded','database':'unavailable'}
@app.get('/')
def root(): return {'name':settings.app_name,'docs':'/docs'}