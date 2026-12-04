"""Pydantic schemas for the agent status."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

StatusAgent = Literal["DOWN", "UP", "DOING_TASK"]


class StatusResponse(BaseModel):
    """Response of GET /status."""

    status: str
