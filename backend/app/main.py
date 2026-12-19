import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.errors import register_error_handlers
from app.middleware import RateLimitMiddleware, RequestLogMiddleware
from fastapi import Depends

from app.routers import auth, chat, dashboard, diagnostics, obd, vehicles
from app.services.auth import require_user


def create_app() -> FastAPI:
    s = get_settings()
    logging.basicConfig(level=s.log_level.upper(), format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_db()
        log = logging.getLogger("autosense")
        log.info("AutoSense AI starting (llm_mode=%s, model=%s)", s.llm_mode, s.ollama_model)
        if s.llm_mode == "mock":
            log.warning("MOCK MODE is active: AI output is canned test data, not a real model.")
        yield

    app = FastAPI(title=f"{s.app_name} API", version="1.0.0", lifespan=lifespan,
                  description="Local-first automotive diagnostic assistant. All AI inference runs locally via Ollama.")
    app.add_middleware(RateLimitMiddleware, general_per_minute=s.rate_limit_per_minute, llm_per_minute=s.llm_rate_limit_per_minute,
                   auth_per_minute=s.auth_rate_limit_per_minute)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origin_list, allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Content-Type", "Authorization"], expose_headers=["Content-Disposition"])
    register_error_handlers(app)
    app.include_router(auth.router)       # public: request/verify the one-time code
    app.include_router(dashboard.router)  # /api/health is public; /api/dashboard checks the token itself
    for r in (vehicles.router, obd.router, diagnostics.router, chat.router):
        app.include_router(r, dependencies=[Depends(require_user)])
    return app


app = create_app()
