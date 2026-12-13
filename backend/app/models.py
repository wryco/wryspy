from typing import Literal, Optional
from pydantic import BaseModel, Field


GameMode = Literal["standard", "daily", "endurance", "dailies"]


class CreateSessionRequest(BaseModel):
    mode: GameMode = "standard"
    local_date: Optional[str] = Field(
        default=None,
        description="Local date in MM-DD-YYYY format for daily/dailies seeding",
    )
    timezone: Optional[str] = Field(
        default=None,
        description="IANA timezone string from client",
    )


class GuessRequest(BaseModel):
    scan_id: str
    row: int
    col: int
    client_elapsed_ms: Optional[int] = None
