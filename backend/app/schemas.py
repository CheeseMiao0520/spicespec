from datetime import date
from pydantic import BaseModel, Field, ConfigDict


class Body(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Clone(Body):
    from_spec_id: int
    version: str | None = Field(None, pattern=r"^[1-9]\d{0,3}\.\d{1,2}$")
    effective_date: date
    reason: str = Field(min_length=1, max_length=500)


class Edit(Body):
    ingredients: list[str]
    allergens: list[str] | None
    sodium_mg: float | None = Field(ge=0)
    net_weight_g: float | None = Field(gt=0)
    label_version: str
    sites: list[str]
    effective_date: date
    reason: str = Field(min_length=1, max_length=500)
    updated_at: str


class Decision(Body):
    comment: str = Field("", max_length=500)


class Document(Body):
    doc_number: str | None
    issue_date: date | None
    expiry_date: date | None
    missing_fields_json: list[str] = []
