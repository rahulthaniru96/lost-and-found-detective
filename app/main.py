import base64
import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app import claims
from app.config import get_settings
from app.embeddings import backfill, embed_row
from app.extract import extract_attributes
from app.intake import MAX_IMAGE_BYTES, ImageError, build_row, new_token, process_image, token_matches
from app.matching import find_matches
from app.models import (
    AnswerResult,
    AnswersIn,
    Handoff,
    ItemCreate,
    ItemCreated,
    MatchesResponse,
    Notification,
    PublicItem,
    ReturnConfirmed,
    VerificationStart,
)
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


CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; font-src 'self'; "
    "connect-src 'self'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


StorageDep = Annotated[Storage, Depends(get_storage)]
TokenHeader = Annotated[str, Header(alias="X-Manage-Token", min_length=20, max_length=100)]

app = FastAPI(title="Lost & Found Matcher", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi")):  # Swagger UI loads a CDN script
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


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
    storage.delete_expired()  # retention enforced at request time, no background job (serverless)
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


@app.get("/api/items/{item_id}/image", responses={200: {"content": {"image/jpeg": {}}}})
def get_item_image(item_id: UUID, storage: StorageDep) -> Response:
    row = storage.get_image(str(item_id))
    # PII-flagged photos are never served: the page shows a notice instead
    if not row or not row["image_b64"] or (row["attributes"] or {}).get("contains_pii"):
        raise HTTPException(status_code=404, detail="Not found")
    return Response(
        base64.b64decode(row["image_b64"]),
        media_type=row["image_mime"],
        headers={"Cache-Control": "public, max-age=300"},
    )


matches_limit = RateLimiter(limit=10, window_s=60)  # each call spends Gemini quota


@app.get(
    "/api/items/{item_id}/matches", response_model=MatchesResponse, dependencies=[Depends(matches_limit)]
)
def get_matches(
    item_id: UUID,
    storage: StorageDep,
    token: TokenHeader,
):
    return find_matches(storage, _owned_item(storage, item_id, token))


def _owned_item(storage: Storage, item_id: UUID, token: str) -> dict:
    item = storage.get_owner_item(str(item_id))
    # same 404 for unknown item and wrong token: no way to probe which ids exist
    if item is None or not token_matches(token, item["manage_token_hash"]):
        raise HTTPException(status_code=404, detail="Not found")
    return item


def _claim(action: Callable[..., Any], storage: Storage, match_id: UUID, token: str, *args: Any) -> Any:
    try:
        return action(storage, str(match_id), token, *args)
    except claims.ClaimError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


verify_start_limit = RateLimiter(limit=5, window_s=60)
verify_answer_limit = RateLimiter(limit=3, window_s=60)  # strictest: guards against answer guessing
handoff_limit = RateLimiter(limit=10, window_s=60)
return_limit = RateLimiter(limit=5, window_s=60)
notifications_limit = RateLimiter(limit=20, window_s=60)
delete_limit = RateLimiter(limit=5, window_s=60)
ALL_LIMITS = (create_limit, matches_limit, verify_start_limit, verify_answer_limit, handoff_limit,
              return_limit, notifications_limit, delete_limit)  # fmt: skip


@app.delete("/api/items/{item_id}", status_code=204, dependencies=[Depends(delete_limit)])
def delete_item(item_id: UUID, storage: StorageDep, token: TokenHeader) -> Response:
    storage.delete_item(str(_owned_item(storage, item_id, token)["id"]))
    return Response(status_code=204)


@app.post(
    "/api/matches/{match_id}/verification/start",
    response_model=VerificationStart,
    dependencies=[Depends(verify_start_limit)],
)
def start_verification(match_id: UUID, storage: StorageDep, token: TokenHeader):
    return _claim(claims.start_verification, storage, match_id, token)


@app.post(
    "/api/matches/{match_id}/verification/answer",
    response_model=AnswerResult,
    dependencies=[Depends(verify_answer_limit)],
)
def answer_verification(match_id: UUID, body: AnswersIn, storage: StorageDep, token: TokenHeader):
    return _claim(claims.submit_answers, storage, match_id, token, body.answers)


@app.get("/api/matches/{match_id}/handoff", response_model=Handoff, dependencies=[Depends(handoff_limit)])
def get_handoff(match_id: UUID, storage: StorageDep, token: TokenHeader):
    return _claim(claims.handoff, storage, match_id, token)


@app.post(
    "/api/matches/{match_id}/confirm-return",
    response_model=ReturnConfirmed,
    dependencies=[Depends(return_limit)],
)
def confirm_return(match_id: UUID, storage: StorageDep, token: TokenHeader):
    return _claim(claims.confirm_return, storage, match_id, token)


@app.get(
    "/api/items/{item_id}/notifications",
    response_model=list[Notification],
    dependencies=[Depends(notifications_limit)],
)
def get_notifications(item_id: UUID, storage: StorageDep, token: TokenHeader):
    return storage.list_notifications(str(_owned_item(storage, item_id, token)["id"]))


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
