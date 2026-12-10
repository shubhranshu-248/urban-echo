"""Import every model so Alembic sees the full schema."""

from urban_echo.core.audit import AuditEvent
from urban_echo.core.db import Base
from urban_echo.core.ratelimit import RateLimitBucket
from urban_echo.geo.models import Area
from urban_echo.identity.models import User, UserSession
from urban_echo.issues.models import Issue, IssueEvent
from urban_echo.reports.models import Evidence, Report
from urban_echo.taxonomy.models import Category

__all__ = [
    "AuditEvent",
    "Area",
    "Base",
    "Category",
    "Evidence",
    "Issue",
    "IssueEvent",
    "RateLimitBucket",
    "Report",
    "User",
    "UserSession",
]
