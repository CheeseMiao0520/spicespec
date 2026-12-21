from fastapi import APIRouter, Header, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from typing import Annotated
from ..models import Session

router = APIRouter()


def session():
    with Session.begin() as db:
        yield db
        db.flush()


DB = Annotated[object, Depends(session, scope="function")]


def operator(x_actor: str = Header("Maya Chen")):
    if x_actor not in ["Maya Chen", "Oliver Park", "Eva Brooks"]:
        raise HTTPException(422, "Select a demo actor")
    return x_actor


Actor = Annotated[str, Depends(operator)]


def asdict(obj):
    return jsonable_encoder(obj)
