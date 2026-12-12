from fastapi import APIRouter

from app.api.v1.endpoints import auth, boards, children, events, pictograms

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(children.router, prefix="/children", tags=["children"])
api_router.include_router(boards.router, prefix="/boards", tags=["boards"])
api_router.include_router(pictograms.router, prefix="/pictograms", tags=["pictograms"])
api_router.include_router(events.router, prefix="/events", tags=["events"])
