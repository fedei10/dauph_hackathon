import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.child import ChildAccessRole
from app.schemas.common import ORMModel


class UserRead(ORMModel):
    id: uuid.UUID
    clerk_user_id: str
    email: str | None
    display_name: str | None
    created_at: datetime


class ChildAccessSummary(BaseModel):
    child_id: uuid.UUID
    display_name: str
    role: ChildAccessRole


class MeRead(BaseModel):
    user: UserRead
    children: list[ChildAccessSummary]

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "user": {
                        "id": "0b6f4a0e-3c55-4d3e-9a51-1d2f7c8e9a10",
                        "clerk_user_id": "user_2abcDEFghiJKLmnoPQR",
                        "email": None,
                        "display_name": None,
                        "created_at": "2026-12-12T10:00:00Z",
                    },
                    "children": [
                        {
                            "child_id": "5a1c2b3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
                            "display_name": "Adam",
                            "role": "owner",
                        }
                    ],
                }
            ]
        }
    )
