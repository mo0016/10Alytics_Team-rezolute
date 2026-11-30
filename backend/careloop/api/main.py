"""Case projections and permission-checked transfers for the fictional demo."""

import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBasic, HTTPBasicCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from psycopg import Connection
from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool, field_validator, model_validator

from careloop.evidence.recovery import ROOT, recovery_evidence
from careloop.operations import demo, store
from careloop.operations.rules import WAT, CaseFacts, CaseSnapshot, snapshot

@asynccontextmanager
async def lifespan(app: FastAPI):
    store.initialize()
    yield


app = FastAPI(title="CareLoop case workflow", lifespan=lifespan)


class Identity(BaseModel):
    role: Literal["coordinator", "stores"]
    hospital: Literal["A", "B"]


class DemoIdentity(Identity):
    workspace_case_id: str


_accounts = {
    "coordinator": (Identity(role="coordinator", hospital="A"), "CARELOOP_COORDINATOR_PASSWORD"),
    "stores": (Identity(role="stores", hospital="B"), "CARELOOP_STORES_PASSWORD"),
}
_basic = HTTPBasic(auto_error=False, realm="CareLoop")
_bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(401, "Valid sign-in credentials are required.",
                         headers={"WWW-Authenticate": 'Basic realm="CareLoop"'})


def identify(
    credentials: Annotated[HTTPBasicCredentials | None, Depends(_basic)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Identity | None:
    if bearer is not None:
        access = demo.authenticate(bearer.credentials)
        if access is None:
            raise HTTPException(401, "Demo access expired or is unavailable. Start a new demo to continue.")
        case_id, role = access
        return DemoIdentity(role=role, hospital=_accounts[role][0].hospital, workspace_case_id=case_id)
    if credentials is None:
        return None
    account = _accounts.get(credentials.username)
    if account is not None:
        identity, password_env = account
        expected = os.environ.get(password_env)
        if expected and secrets.compare_digest(credentials.password.encode(), expected.encode()):
            return identity
    raise unauthorized()


OptionalActor = Annotated[Identity | None, Depends(identify)]


def require_actor(actor: OptionalActor) -> Identity:
    if actor is None:
        raise unauthorized()
    return actor


Actor = Annotated[Identity, Depends(require_actor)]


def scoped(case: CaseFacts, actor: Identity) -> None:
    hospital = case.local_hospital if actor.role == "coordinator" else case.donor_hospital
    if actor.hospital != hospital:
        raise store.CaseNotFound


def read_authorized_case(
    conn: Connection, case_id: str, actor: Identity | None, *, lock: bool = False
) -> CaseFacts:
    if isinstance(actor, DemoIdentity):
        if case_id != store.SAMPLE_CASE:
            raise store.CaseNotFound
        return store.read_case(conn, actor.workspace_case_id, lock=lock)
    if case_id.startswith(demo.CASE_PREFIX):
        raise store.CaseNotFound
    if case_id != store.SAMPLE_CASE and actor is None:
        raise unauthorized()
    case = store.read_case(conn, case_id, lock=lock)
    if actor is not None:
        scoped(case, actor)
    return case


def case_view(case: CaseFacts, actor: Identity | None) -> CaseSnapshot:
    return demo.case_snapshot(case) if isinstance(actor, DemoIdentity) else snapshot(case)


def require_role(actor: Identity, role: Literal["coordinator", "stores"]) -> None:
    if actor.role != role:
        raise HTTPException(403, f"This action requires the {role} role.")


@app.exception_handler(store.CaseNotFound)
async def case_not_found(request: Request, exc: store.CaseNotFound):
    return JSONResponse({"detail": "Case not found."}, status_code=404)


@app.exception_handler(store.Conflict)
async def conflict(request: Request, exc: store.Conflict):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.middleware("http")
async def protect_case_requests(request: Request, call_next):
    # Browsers can send cached Basic credentials with a cross-origin form POST.
    if request.method in {"PATCH", "POST"} and request.headers.get("sec-fetch-site") in {"same-site", "cross-site"}:
        return JSONResponse({"detail": "Use the same-origin case screen for this action."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class CasePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    staff: StrictBool | None = None
    room: StrictBool | None = None
    transfer_at: AwareDatetime | None = None

    @field_validator("transfer_at", mode="before")
    @classmethod
    def require_dated_string(cls, value):
        if not isinstance(value, str):
            raise ValueError("Supply an ISO 8601 date and time with a UTC offset.")
        return datetime.fromisoformat(value)

    @field_validator("transfer_at")
    @classmethod
    def normalize_transfer(cls, value: datetime) -> datetime:
        return value.astimezone(WAT)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("Supply at least one of staff, room or transfer_at.")
        return self


@app.get("/api/demo")
def demo_availability() -> dict[str, bool]:
    return {"enabled": demo.enabled()}


@app.post("/api/demo", status_code=201)
def start_demo() -> demo.DemoSession:
    if not demo.enabled():
        raise HTTPException(404, "Demo access is not enabled.")
    try:
        return demo.create_session()
    except demo.DemoCapacityReached:
        raise HTTPException(503, "Demo capacity is full. Please try again later.") from None


@app.get("/api/evidence/recovery")
def get_recovery_evidence() -> dict:
    try:
        return recovery_evidence()
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(503, "The recovery evidence files are unavailable or incomplete.") from error


@app.get("/api/evidence/board-report", response_class=FileResponse)
def board_report() -> FileResponse:
    return FileResponse(ROOT / "reports/CareLoop Board Report.pdf", media_type="application/pdf",
                        filename="CareLoop Board Report.pdf", content_disposition_type="inline")


@app.get("/api/me")
def me(actor: Actor) -> Identity:
    return Identity(role=actor.role, hospital=actor.hospital)


@app.get("/api/cases/{case_id}")
def get_case(case_id: str, actor: OptionalActor) -> CaseSnapshot:
    with store.connection() as conn:
        return case_view(read_authorized_case(conn, case_id, actor), actor)


@app.patch("/api/cases/{case_id}")
def patch_case(case_id: str, patch: CasePatch, actor: Actor) -> CaseSnapshot:
    require_role(actor, "coordinator")
    with store.connection() as conn:
        case = read_authorized_case(conn, case_id, actor, lock=True)
        return case_view(store.edit_case(conn, case, patch.model_dump(exclude_unset=True)), actor)


@app.post("/api/cases/{case_id}/reserve")
def reserve(case_id: str, actor: Actor) -> CaseSnapshot:
    require_role(actor, "stores")
    with store.connection() as conn:
        case = read_authorized_case(conn, case_id, actor, lock=True)
        return case_view(store.reserve(conn, case), actor)


@app.post("/api/cases/{case_id}/receive")
def receive(case_id: str, actor: Actor) -> CaseSnapshot:
    require_role(actor, "coordinator")
    with store.connection() as conn:
        case = read_authorized_case(conn, case_id, actor, lock=True)
        return case_view(store.receive(conn, case), actor)


if web_dist := os.environ.get("CARELOOP_WEB_DIST"):
    web_root = Path(web_dist).resolve(strict=True)
    app.mount("/assets", StaticFiles(directory=web_root / "assets"), name="web-assets")

    @app.get("/", include_in_schema=False, response_class=FileResponse)
    @app.get("/login", include_in_schema=False, response_class=FileResponse)
    def web_shell() -> FileResponse:
        return FileResponse(web_root / "index.html", media_type="text/html")
