"""Connects each kind of job to the code that does it."""
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session


@dataclass
class Handler:
    run: Callable[[Session, int], None]
    give_up: Callable[[Session, int, str], None]  # called once when all attempts have failed
    max_attempts: int


HANDLERS: dict[str, Handler] = {}
