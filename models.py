from sqlalchemy import Index
from sqlmodel import Field, SQLModel


class LeadRecord(SQLModel, table=True):
    __table_args__ = (
        Index(
            "uq_leadrecord_source_external_id",
            "source",
            "external_id",
            unique=True,
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    name: str
    email: str | None = Field(default=None, unique=True, index=True)
    monthly_bill: float
    status: str
    source: str = Field(default="api", sa_column_kwargs={"server_default": "api"})
    external_id: str | None = Field(default=None)