"""Framework facade — the base classes every module extends.

Import as:

    from app.framework import BaseModel, BaseDTO, Repository, Service, Controller
"""

from app.framework.controller import Controller
from app.framework.dto import BaseDTO, register_dto
from app.framework.model import BaseModel, utcnow
from app.framework.repository import Repository
from app.framework.service import PrivateFields, Service, ServiceOptions

__all__ = [
    "BaseModel",
    "BaseDTO",
    "register_dto",
    "Repository",
    "Service",
    "ServiceOptions",
    "PrivateFields",
    "Controller",
    "utcnow",
]
