from fastapi import APIRouter

from app.api.v1.endpoints import agents, auth, boards, children, events, pictograms, speech, support

api_router = APIRouter()
api_router.include_router(support.router, tags=["support"])
api_router.include_router(agents.router, tags=["personalization"])
api_router.include_router(speech.router, prefix="/speech", tags=["speech"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(children.router, prefix="/children", tags=["children"])
api_router.include_router(boards.router, prefix="/boards", tags=["boards"])
api_router.include_router(pictograms.router, prefix="/pictograms", tags=["pictograms"])
api_router.include_router(events.router, prefix="/events", tags=["events"])
