from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()


class Lead(BaseModel):
    name: str
    email: str | None = None
    monthly_bill: float = Field(ge=0, allow_inf_nan=False)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/leads/qualify")
def qualify(leads: list[Lead]):
    results = []
    for lead in leads:
        has_email = bool(lead.email and lead.email.strip())
        if has_email and lead.monthly_bill >= 3000:
            status = "qualified"
        else:
            status = "unqualified"
        results.append({**lead.model_dump(), "status": status})
    return results