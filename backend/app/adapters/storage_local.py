import uuid
from pathlib import Path

from app.core.config import settings


class LocalDiskStorageAdapter:
    """Stores student uploaded PDFs in an isolated non-public directory."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or settings.storage_path).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def resolve_safe_path(self, key: str) -> Path:
        target = (self.base_dir / key).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage key path traversal attempt")
        return target

    async def save_bytes(self, key: str, data: bytes) -> str:
        target = self.resolve_safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    async def read_bytes(self, key: str) -> bytes:
        target = self.resolve_safe_path(key)
        return target.read_bytes()

    async def delete(self, key: str) -> None:
        target = self.resolve_safe_path(key)
        if target.exists():
            target.unlink()

    @staticmethod
    def build_student_plan_key(student_id: uuid.UUID, plan_id: uuid.UUID) -> str:
        return f"plans/{student_id}/{plan_id}.pdf"
