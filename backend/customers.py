"""A customer's user: the email says who they are. The other details are needed only the first time."""

from fastapi import HTTPException
from pydantic import BaseModel, Field

import storage


class User(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    name: str = Field(default="", max_length=80)
    phone: str = Field(default="", max_length=30)
    address: str = Field(default="", max_length=120)


def add_if_new(user: User):
    if storage.find_customer(user.email):
        return
    name, phone, address = (" ".join(text.split()) for text in (user.name, user.phone, user.address))  # on one line, for the emails
    if not (name and phone):
        raise HTTPException(422, "Please fill in the name and phone.")
    storage.add_customer(user.email, name, phone, address)
