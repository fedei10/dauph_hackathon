import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, UnprocessableError
from app.models.user import User
from app.models.vocabulary import Vocabulary
from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.common import PageParams
from app.schemas.vocabulary import VocabularyCreate
from app.services.authorization import EDIT_ROLES, require_child_role


def ensure_vocabulary_belongs_to_child(vocab: Vocabulary, child_id: uuid.UUID) -> None:
    """Consistency rule: a child's board, or event, may only use shared vocabulary
    (child_id NULL) or that child's own personal vocabulary."""
    if vocab.child_id is not None and vocab.child_id != child_id:
        raise UnprocessableError("Vocabulary item belongs to another child")


async def create_vocabulary(
    session: AsyncSession,
    data: VocabularyCreate,
    *,
    child_id: uuid.UUID | None = None,
    user: User | None = None,
) -> Vocabulary:
    """child_id=None creates shared vocabulary (seed/admin path). With a child, the user must
    be able to edit that child."""
    if child_id is not None:
        if user is None:
            raise ValueError("user is required to create child-specific vocabulary")
        await require_child_role(session, user, child_id, EDIT_ROLES)
    vocab = await VocabularyRepository(session).store(Vocabulary(child_id=child_id, **data.model_dump()))
    await session.commit()
    return vocab


async def list_for_child(
    session: AsyncSession, user: User, child_id: uuid.UUID, params: PageParams
) -> tuple[list[Vocabulary], int]:
    await require_child_role(session, user, child_id)
    return await VocabularyRepository(session).available_for_child(child_id, params)


async def get_usable_for_child(
    session: AsyncSession, vocabulary_id: uuid.UUID, child_id: uuid.UUID
) -> Vocabulary:
    vocab = await VocabularyRepository(session).get_by_id(vocabulary_id)
    if vocab is None:
        raise NotFoundError("Vocabulary item not found")
    ensure_vocabulary_belongs_to_child(vocab, child_id)
    return vocab
