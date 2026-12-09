import logging
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app.config import get_settings
from app.embeddings import backfill, embed_row
from app.extract import extract_attributes
from app.intake import MAX_IMAGE_BYTES, ImageError, build_row, new_token, process_image, token_matches
from app.matching import find_matches
from app.models import ItemCreate, ItemCreated, MatchesResponse, PublicItem
from app.ratelimit import RateLimiter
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
        backfill(get_storage())
    except Exception as exc:  # noqa: BLE001 - app must still start; log the type only, never details
        log.warning("seed skipped: %s", type(exc).__name__)
    yield


StorageDep = Annotated[Storage, Depends(get_storage)]

app = FastAPI(title="Lost & Found Matcher", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


create_limit = RateLimiter(limit=5, window_s=60)


@app.post("/api/items", response_model=ItemCreated, status_code=201, dependencies=[Depends(create_limit)])
async def create_item(request: Request, storage: StorageDep):
    # Multipart read by hand: FastAPI cannot combine a Form() model with a File() parameter.
    raw = await request.form()
    image = raw.get("image")
    try:
        form = ItemCreate.model_validate({k: v for k, v in raw.items() if k != "image"})
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_input=False)) from exc
    image_jpeg = None
    if isinstance(image, UploadFile) and image.filename:
        try:
            image_jpeg = process_image(await image.read(MAX_IMAGE_BYTES + 1))
        except ImageError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await run_in_threadpool(save_report, storage, form, image_jpeg)


def save_report(storage: Storage, form: ItemCreate, image_jpeg: bytes | None) -> ItemCreated:
    extraction = extract_attributes(form.description, image_jpeg)
    token, token_hash = new_token()
    row = build_row(form, extraction, image_jpeg, token_hash, get_settings().retention_days)
    row["embedding"] = embed_row(row)
    item_id = storage.insert_item(row)
    return ItemCreated(id=item_id, manage_token=token, extraction="done" if extraction else "pending")


@app.get("/api/items", response_model=list[PublicItem])
def list_items(storage: StorageDep):
    return storage.list_items()


@app.get("/api/items/{item_id}", response_model=PublicItem)
def get_item(item_id: UUID, storage: StorageDep):
    item = storage.get_item(str(item_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Not found")
    return item


matches_limit = RateLimiter(limit=10, window_s=60)  # each call spends Gemini quota


@app.get(
    "/api/items/{item_id}/matches", response_model=MatchesResponse, dependencies=[Depends(matches_limit)]
)
def get_matches(
    item_id: UUID,
    storage: StorageDep,
    x_manage_token: Annotated[str, Header(min_length=20, max_length=100)],
):
    item = storage.get_owner_item(str(item_id))
    # same 404 for unknown item and wrong token: no way to probe which ids exist
    if item is None or not token_matches(x_manage_token, item["manage_token_hash"]):
        raise HTTPException(status_code=404, detail="Not found")
    return find_matches(storage, item)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
