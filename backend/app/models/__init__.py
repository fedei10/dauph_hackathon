"""Import every model so Base.metadata is complete for Alembic and relationship resolution."""

from app.models.agent import AgentRun, AgentRunStatus, Approval, ApprovalStatus, ApprovalSubjectType
from app.models.audio import AudioAsset
from app.models.board import BoardTile, CommunicationBoard
from app.models.child import ChildAccess, ChildAccessRole, ChildProfile
from app.models.event import CommunicationEvent, CommunicationEventType
from app.models.exercise import Exercise, ExerciseSession, ExerciseStatus, ExerciseType
from app.models.goal import CommunicationGoal, GoalStatus, LearningPlan, ReviewStatus
from app.models.memory import PreferenceMemory
from app.models.pictogram import Pictogram
from app.models.story import SocialStory, SocialStoryPage
from app.models.user import User
from app.models.vocabulary import Vocabulary, VocabularyCategory

__all__ = [
    "AgentRun",
    "AgentRunStatus",
    "Approval",
    "ApprovalStatus",
    "ApprovalSubjectType",
    "AudioAsset",
    "BoardTile",
    "ChildAccess",
    "ChildAccessRole",
    "ChildProfile",
    "CommunicationBoard",
    "CommunicationEvent",
    "CommunicationEventType",
    "CommunicationGoal",
    "Exercise",
    "ExerciseSession",
    "ExerciseStatus",
    "ExerciseType",
    "GoalStatus",
    "LearningPlan",
    "Pictogram",
    "PreferenceMemory",
    "ReviewStatus",
    "SocialStory",
    "SocialStoryPage",
    "User",
    "Vocabulary",
    "VocabularyCategory",
]
