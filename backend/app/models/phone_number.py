"""A phone is text so a leading zero is preserved across all API inputs."""
import re
from typing import Annotated, Optional
from pydantic import AfterValidator, BeforeValidator

PHONE_ERROR = "Số điện thoại phải gồm đúng 10 chữ số (0–9)."


def validate_phone_number(value: str) -> str:
    if not re.fullmatch(r"[0-9]{10}", value):
        raise ValueError(PHONE_ERROR)
    return value


PhoneNumber = Annotated[str, AfterValidator(validate_phone_number)]
OptionalPhoneNumber = Annotated[
    Optional[PhoneNumber],
    BeforeValidator(lambda value: None if value == "" else value),
]
