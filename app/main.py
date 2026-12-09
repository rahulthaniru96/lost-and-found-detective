import logging
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.models import PublicItem
from app.seed import seed_if_empty
from app.storage import Storage

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@lru_cache
def get_storage() -> Storage:
    return Storage.from_env()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        seed_if_empty(get_storage())
    except Exception as exc:  # noqa: BLE001 - app must still start; log the type only, never details
        log.warning("seed skipped: %s", type(exc).__name__)
    yield


StorageDep = Annotated[Storage, Depends(get_storage)]

app = FastAPI(title="Lost & Found Matcher", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/items", response_model=list[PublicItem])
def list_items(storage: StorageDep):
    return storage.list_items()


@app.get("/api/items/{item_id}", response_model=PublicItem)
def get_item(item_id: UUID, storage: StorageDep):
    item = storage.get_item(str(item_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Not found")
    return item


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
