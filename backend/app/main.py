"""
ANVAYA NOVA - Bio-Quality AI Core: FastAPI Application Entrypoint
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from backend.app.config import settings
from backend.app.database.init_db import init_db
from backend.app.routes import (
    auth,
    health,
    crops,
    grading,
    market,
    vision,
    post_harvest,
    value_addition,
    quality,
    farmer,
    decision,
    admin,
    listings,
    procurement,
    offers,
    contracts,
    deliveries,
    settlements,
    industries,
    b2c,
    provenance,
    crop_knowledge,
    decision_support,
)

# Configure standard logging without leaking secrets or payload data
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("anvaya_nova_backend")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context: initialize database and load reference records."""
    logger.info("Initializing ANVAYA NOVA SQLite database and reference registries...")
    try:
        init_db()
        logger.info("Database and reference tables successfully initialized.")
    except Exception as ex:
        logger.error(f"Error during database initialization: {ex}", exc_info=True)
    yield
    logger.info("Shutting down ANVAYA NOVA backend application.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core API.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure Cross-Origin Resource Sharing (CORS) for local frontend clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Custom Validation Error Handler for consistent JSON format
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(f"Request validation error on {request.url.path}")
    # ``exc.errors()`` can carry non-serialisable ``ctx`` values (e.g. a ValueError raised inside a
    # field validator). Sanitise each entry so the client always receives valid JSON.
    clean_errors = []
    for err in exc.errors():
        item = {k: v for k, v in err.items() if k != "ctx"}
        ctx = err.get("ctx") or {}
        if ctx:
            item["ctx"] = {k: str(v) for k, v in ctx.items()}
        clean_errors.append(item)

    return JSONResponse(
        status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
        content={
            "detail": {
                "code": "validation_error",
                "message": "One or more fields are invalid.",
                "details": clean_errors,
            },
            "error": "Validation Error",
            "path": request.url.path,
        },
    )

# Custom Internal Error Handler
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled server exception on {request.url.path}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred while processing the agricultural request.",
            "path": request.url.path
        }
    )

# Mount API Routers under /api/v1
app.include_router(health.router, prefix=settings.API_V1_STR)
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(crops.router, prefix=settings.API_V1_STR)
app.include_router(grading.router, prefix=settings.API_V1_STR)
app.include_router(market.router, prefix=settings.API_V1_STR)
app.include_router(vision.router, prefix=settings.API_V1_STR)
app.include_router(post_harvest.router, prefix=settings.API_V1_STR)
app.include_router(value_addition.router, prefix=settings.API_V1_STR)
app.include_router(quality.router, prefix=settings.API_V1_STR)
app.include_router(farmer.router, prefix=settings.API_V1_STR)
app.include_router(decision.router, prefix=settings.API_V1_STR)
app.include_router(admin.router, prefix=settings.API_V1_STR)
app.include_router(listings.router, prefix=settings.API_V1_STR)
app.include_router(procurement.router, prefix=settings.API_V1_STR)
app.include_router(offers.router, prefix=settings.API_V1_STR)
app.include_router(contracts.router, prefix=settings.API_V1_STR)
app.include_router(deliveries.router, prefix=settings.API_V1_STR)
app.include_router(settlements.router, prefix=settings.API_V1_STR)
app.include_router(industries.router, prefix=settings.API_V1_STR)
app.include_router(b2c.router, prefix=settings.API_V1_STR)
app.include_router(provenance.router, prefix=settings.API_V1_STR)
app.include_router(crop_knowledge.router, prefix=settings.API_V1_STR)
app.include_router(decision_support.router, prefix=settings.API_V1_STR)

@app.get("/", tags=["Root"])
def root():
    """Root navigation endpoint pointing to API documentation and version."""
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "operational",
        "documentation": "/docs",
        "health_endpoint": f"{settings.API_V1_STR}/health",
        "crops_endpoint": f"{settings.API_V1_STR}/crops",
        "market_status_endpoint": f"{settings.API_V1_STR}/market/status",
        "vision_inference_endpoint": f"{settings.API_V1_STR}/vision/inference",
        "post_harvest_endpoint": f"{settings.API_V1_STR}/post-harvest/crop_tomato",
        "value_addition_endpoint": f"{settings.API_V1_STR}/value-addition/crop_tomato"
    }

