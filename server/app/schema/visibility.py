from enum import Enum


class VisibilityStatus(str, Enum):
    PUBLIC = "public"
    PRIVATE = "private"


class GenerationStatus(str,Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    IDLE = "idle"
