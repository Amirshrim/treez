"""A customer's user: the email says who they are. The other details are needed only the first time."""

from fastapi import HTTPException
from pydantic import BaseModel, Field

import storage


class User(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    name: str = Field(default="", max_length=80)
    phone: str = Field(default="", max_length=30)
    address: str = Field(default="", max_length=120)


def typed_details(user: User):
    """What was typed for this request."""
    details = {key: " ".join(getattr(user, key).split()) for key in ("name", "phone", "address")}  # on one line, for the emails
    if not (details["name"] and details["phone"]):
        raise HTTPException(422, "Please fill in the name and phone.")
    return details


def details_of(user: User):
    """A customer we know doesn't type them again."""
    known = storage.find_customer(user.email)
    return {key: known[key] for key in ("name", "phone", "address")} if known else typed_details(user)
