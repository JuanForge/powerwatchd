from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

class Status(StrictModel):
    status: bool
    battery_charge: int = Field(ge=0, le=100)
    raw: dict[str, str]