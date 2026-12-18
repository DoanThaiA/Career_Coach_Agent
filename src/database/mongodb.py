"""MongoDB access layer (Motor, async)."""

from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase

from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)

CV_COLLECTION = "cv_documents"
JD_COLLECTION = "jd_documents"

# Fields a client is never allowed to overwrite through the update endpoints.
_PROTECTED_FIELDS = {"_id", "id", "task_id", "original_file_path", "created_at"}


def _to_object_id(doc_id: str) -> ObjectId | None:
    try:
        return ObjectId(doc_id)
    except (InvalidId, TypeError):
        return None


def _serialize(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is not None:
        doc["_id"] = str(doc["_id"])
    return doc


class MongoDB:
    """Process-wide Motor client holder.

    Motor binds to the event loop it was first used on, so the Celery worker
    calls `reset()` whenever it creates a new loop.
    """

    _client: AsyncIOMotorClient | None = None

    @classmethod
    def client(cls) -> AsyncIOMotorClient:
        if cls._client is None:
            logger.info("Connecting to MongoDB database '%s'", settings.MONGO_DB_NAME)
            cls._client = AsyncIOMotorClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000, tz_aware=True)
        return cls._client

    @classmethod
    def db(cls) -> AsyncIOMotorDatabase:
        return cls.client()[settings.MONGO_DB_NAME]

    @classmethod
    def collection(cls, name: str) -> AsyncIOMotorCollection:
        return cls.db()[name]

    @classmethod
    def reset(cls) -> None:
        if cls._client is not None:
            cls._client.close()
        cls._client = None

    @classmethod
    async def ping(cls) -> bool:
        try:
            await cls.client().admin.command("ping")
            return True
        except Exception:
            return False

    @classmethod
    async def ensure_indexes(cls) -> None:
        """Create indexes (idempotent)."""
        for name in (CV_COLLECTION, JD_COLLECTION):
            await cls.collection(name).create_index("task_id")
            await cls.collection(name).create_index("created_at")
        logger.info("MongoDB indexes ensured")


class DocumentRepository:
    """CRUD for parsed CV / JD documents stored in a single collection."""

    def __init__(self, collection_name: str, display_field: str):
        self._collection_name = collection_name
        # Dotted path used as the human-readable label in list views.
        self._display_field = display_field

    @property
    def _col(self) -> AsyncIOMotorCollection:
        return MongoDB.collection(self._collection_name)

    async def insert(self, data: dict[str, Any]) -> str:
        doc = {**data, "created_at": datetime.now(UTC)}
        result = await self._col.insert_one(doc)
        logger.info("Inserted document %s into %s", result.inserted_id, self._collection_name)
        return str(result.inserted_id)

    async def get(self, doc_id: str) -> dict[str, Any] | None:
        oid = _to_object_id(doc_id)
        if oid is None:
            return None
        return _serialize(await self._col.find_one({"_id": oid}))

    async def list_summaries(self, limit: int = 500) -> list[dict[str, str]]:
        projection = {self._display_field: 1, "original_file_path": 1}
        cursor = self._col.find({}, projection).sort("_id", -1).limit(limit)
        items = []
        async for doc in cursor:
            label: Any = doc
            for part in self._display_field.split("."):
                label = label.get(part) if isinstance(label, dict) else None
            items.append({"id": str(doc["_id"]), "label": label or doc.get("original_file_path") or "Unknown"})
        return items

    async def update(self, doc_id: str, data: dict[str, Any]) -> bool:
        """Return True if the document exists (whether or not anything changed)."""
        oid = _to_object_id(doc_id)
        if oid is None:
            return False
        update = {k: v for k, v in data.items() if k not in _PROTECTED_FIELDS}
        if not update:
            return await self._col.count_documents({"_id": oid}, limit=1) > 0
        result = await self._col.update_one({"_id": oid}, {"$set": update})
        return result.matched_count > 0

    async def delete(self, doc_id: str) -> bool:
        oid = _to_object_id(doc_id)
        if oid is None:
            return False
        result = await self._col.delete_one({"_id": oid})
        return result.deleted_count > 0


cv_repository = DocumentRepository(CV_COLLECTION, display_field="candidate_info.full_name")
jd_repository = DocumentRepository(JD_COLLECTION, display_field="job_info.job_title")
