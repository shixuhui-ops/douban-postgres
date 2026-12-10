from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from pathlib import Path
from fastapi.staticfiles import StaticFiles

from app.api.auth import router as auth_router
from app.core.config import get_settings
from app.db.session import get_db
from app.api.works import router as works_router
from app.api.ratings import router as ratings_router
from app.api.reviews import router as reviews_router
from app.api.statuses import router as statuses_router
from app.api.reading_lists import router as reading_lists_router
from app.api.social import router as social_router
from app.api.records import router as records_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
)

app.include_router(auth_router)
app.include_router(works_router)
app.include_router(ratings_router)
app.include_router(reviews_router)
app.include_router(statuses_router)
app.include_router(reading_lists_router)
app.include_router(social_router)
app.include_router(records_router)

@app.get("/health", tags=["system"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        ) from exc

    return {"status": "ok", "database": "ok"}

app.mount(
    "/",
    StaticFiles(
        directory=Path(__file__).resolve().parent / "static",
        html=True,
    ),
    name="static",
)
