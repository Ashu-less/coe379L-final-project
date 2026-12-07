"""Output contract shared with the application team."""
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, StringConstraints

OrderId = Annotated[StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RefundProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["proposal"]
    order_id: OrderId
    amount_cents: StrictInt


class Clarification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["clarification"]
    question: Annotated[StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


Extraction = Annotated[Union[RefundProposal, Clarification], Field(discriminator="status")]


class ExtractionEnvelope(BaseModel):
    """Validates exactly one response type via the status discriminator."""
    model_config = ConfigDict(extra="forbid", strict=True)
    result: Extraction
