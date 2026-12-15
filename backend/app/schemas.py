"""Small building blocks shared by the request models."""
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints


def _no_null(value: str) -> str:
    if "\x00" in value:  # PostgreSQL cannot store it
        raise ValueError("must not contain null characters")
    return value


def _strong(value: str) -> str:
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("must contain a letter and a digit")
    return value


# One line of text without control characters, safe for email subjects too.
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")]
Text = Annotated[str, StringConstraints(max_length=50_000), AfterValidator(_no_null)]
Code = Annotated[str, StringConstraints(max_length=100_000), AfterValidator(_no_null)]
CaseText = Annotated[str, StringConstraints(max_length=2_000_000), AfterValidator(_no_null)]
NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=200), AfterValidator(_strong)]
Email = Annotated[EmailStr, AfterValidator(lambda value: value.lower())]
Language = Literal["python", "cpp", "java"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
