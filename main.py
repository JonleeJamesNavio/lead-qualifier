import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field as DBField, Session, SQLModel, create_engine, select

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

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        return value or None  # blank becomes None, meaning "no email"


class LeadRecord(SQLModel, table=True):
    id: int | None = DBField(default=None, primary_key=True)
    name: str
    email: str | None = DBField(default=None, unique=True, index=True)
    monthly_bill: float
    status: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/leads/qualify", dependencies=[Depends(require_api_key)])
def qualify(
    leads: Annotated[
        list[Lead], Body(min_length=1, max_length=MAX_LEADS_PER_REQUEST)
    ],
    session: SessionDep,
):
    saved = []
    for lead in leads:
        if lead.email and lead.monthly_bill >= 3000:
            status = "qualified"
        else:
            status = "unqualified"

        record = None
        if lead.email:
            record = session.exec(
                select(LeadRecord).where(LeadRecord.email == lead.email)
            ).first()

        if record:  # same email seen before: update instead of duplicating
            record.name = lead.name
            record.monthly_bill = lead.monthly_bill
            record.status = status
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
):
    query = select(LeadRecord)
    if status:
        query = query.where(LeadRecord.status == status)
    return session.exec(query).all()