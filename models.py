from sqlmodel import Field, SQLModel


class LeadRecord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    email: str | None = Field(default=None, unique=True, index=True)
    monthly_bill: float
    status: str
    source: str = Field(default="api", sa_column_kwargs={"server_default": "api"})