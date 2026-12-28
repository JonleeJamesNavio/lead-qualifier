import os
import secrets
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, create_engine, select

from models import LeadRecord

load_dotenv()
API_KEY = os.getenv("LEAD_API_KEY")
if not API_KEY:
    raise RuntimeError("LEAD_API_KEY is not set. Add it to your .env file.")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///leads.db")
MAX_LEADS_PER_REQUEST = 100

engine = create_engine(DATABASE_URL)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: str | None = Security(api_key_header)):
    if not provided or not secrets.compare_digest(
        provided.encode(), API_KEY.encode()
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


class Lead(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=254)
    monthly_bill: float = Field(ge=0, allow_inf_nan=False)
    source: str = Field(
        default="api", min_length=1, max_length=50, pattern=r"^[a-z0-9_.-]+$"
    )
    external_id: str | None = Field(default=None, max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        return value or None  # blank becomes None, meaning "no email"

    @field_validator("source", mode="before")
    @classmethod
    def normalize_source(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("external_id")
    @classmethod
    def normalize_external_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}


def find_existing(session: Session, lead: Lead) -> LeadRecord | None:
    """A lead is known by its email, or else by its source and external id."""
    if lead.email:
        record = session.exec(
            select(LeadRecord).where(LeadRecord.email == lead.email)
        ).first()
        if record:
            return record
    if lead.external_id:
        return session.exec(
            select(LeadRecord).where(
                LeadRecord.source == lead.source,
                LeadRecord.external_id == lead.external_id,
            )
        ).first()
    return None


@app.post("/leads/qualify", dependencies=[Depends(require_api_key)])
def qualify(
    leads: Annotated[
        list[Lead], Body(min_length=1, max_length=MAX_LEADS_PER_REQUEST)
    ],
    session: SessionDep,
):
    saved = []
    for lead in leads:
        record = find_existing(session, lead)

        # An update without an email keeps the email we already know.
        email = lead.email or (record.email if record else None)
        if email and lead.monthly_bill >= 3000:
            status = "qualified"
        else:
            status = "unqualified"

        if record:
            record.name = lead.name
            record.monthly_bill = lead.monthly_bill
            record.status = status
            if lead.email:
                record.email = lead.email
            if lead.external_id and record.external_id is None:
                record.source = lead.source
                record.external_id = lead.external_id
        else:
            record = LeadRecord(**lead.model_dump(), status=status)

        session.add(record)
        saved.append(record)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409, detail="Conflicting lead data, please retry"
        )
    for record in saved:
        session.refresh(record)
    return saved


@app.get("/leads", dependencies=[Depends(require_api_key)])
def list_leads(
    session: SessionDep,
    status: Literal["qualified", "unqualified"] | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    query = select(LeadRecord)
    if status:
        query = query.where(LeadRecord.status == status)
    query = query.order_by(LeadRecord.id).offset(offset).limit(limit)
    return session.exec(query).all()