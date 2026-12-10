"""Import every model so Alembic sees the full schema."""

from urban_echo.circles.models import Circle, CircleMember
from urban_echo.connect.models import IssueLink, MatchCandidate
from urban_echo.core.audit import AuditEvent
from urban_echo.core.db import Base
from urban_echo.core.ratelimit import RateLimitBucket
from urban_echo.engage.models import Follow, Notification, WatchZone
from urban_echo.geo.models import Area, Place
from urban_echo.identity.models import User, UserSession
from urban_echo.issues.models import Issue, IssueEvent, PrioritySnapshot
from urban_echo.lifecycle.models import IssueNote, Resolution
from urban_echo.reports.models import Evidence, Report
from urban_echo.taxonomy.models import Category
from urban_echo.webhooks.models import WebhookDelivery, WebhookEndpoint

__all__ = [
    "AuditEvent",
    "Circle",
    "CircleMember",
    "WebhookDelivery",
    "WebhookEndpoint",
    "Area",
    "Base",
    "Category",
    "Evidence",
    "Follow",
    "Notification",
    "WatchZone",
    "Issue",
    "IssueEvent",
    "IssueLink",
    "IssueNote",
    "Resolution",
    "MatchCandidate",
    "Place",
    "PrioritySnapshot",
    "RateLimitBucket",
    "Report",
    "User",
    "UserSession",
]
