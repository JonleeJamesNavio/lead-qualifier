import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlmodel import Field as DBField, Session, SQLModel, create_engine, select

load_dotenv()
API_KEY = os.getenv("LEAD_API_KEY")
if not API_KEY:
    raise RuntimeError("LEAD_API_KEY is not set. Add it to your .env file.")

MAX_LEADS_PER_REQUEST = 100

engine = create_engine("sqlite:///leads.db")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: str | None = Security(api_key_header)):
    if not provided or not secrets.compare_digest(
        provided.encode(), API_KEY.encode()
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


class Lead(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=254)
    monthly_bill: float = Field(ge=0, allow_inf_nan=False)


class LeadRecord(SQLModel, table=True):
    id: int | None = DBField(default=None, primary_key=True)
    name: str
    email: str | None = None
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
):
    records = []
    for lead in leads:
        has_email = bool(lead.email and lead.email.strip())
        if has_email and lead.monthly_bill >= 3000:
            status = "qualified"
        else:
            status = "unqualified"
        records.append(LeadRecord(**lead.model_dump(), status=status))

    with Session(engine) as session:
        session.add_all(records)
        session.commit()
        for record in records:
            session.refresh(record)
    return records


@app.get("/leads", dependencies=[Depends(require_api_key)])
def list_leads(status: Literal["qualified", "unqualified"] | None = None):
    query = select(LeadRecord)
    if status:
        query = query.where(LeadRecord.status == status)
    with Session(engine) as session:
        return session.exec(query).all()