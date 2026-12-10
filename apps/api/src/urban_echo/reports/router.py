import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from urban_echo.core import demo, ratelimit
from urban_echo.core.config import get_settings
from urban_echo.core.db import get_db
from urban_echo.core.storage import get_storage
from urban_echo.identity.deps import current_user, optional_user
from urban_echo.identity.models import User
from urban_echo.issues.service import evidence_out
from urban_echo.reports import service
from urban_echo.reports.models import Evidence
from urban_echo.reports.schemas import EvidenceOut, MyReportOut, ReportCreatedOut, ReportCreateIn

router = APIRouter(tags=["reports"])


def _no_demo(user: User) -> None:
    if user.is_demo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=demo.NO_REPORTS)


@router.post("/reports", response_model=ReportCreatedOut, status_code=status.HTTP_201_CREATED)
def create_report(
    body: ReportCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> ReportCreatedOut:
    _no_demo(user)
    ratelimit.enforce(db, "report", str(user.id), get_settings().report_rate_limit, 3600)
    try:
        result = service.create_report(db, user, body)
    except service.ReportRejectedError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None
    return ReportCreatedOut(
        report_id=result.report.id,
        issue_id=result.issue.id,
        issue_ref=result.issue.ref,
        created_issue=result.created_issue,
        held_for_review=bool(result.report.pii_flags),
        pii_flags=result.report.pii_flags,
    )


@router.post("/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def upload_evidence(
    file: Annotated[UploadFile, File(description="JPEG, PNG or WebP photo")],
    photo_lat: Annotated[float | None, Form(ge=-90, le=90)] = None,
    photo_lng: Annotated[float | None, Form(ge=-180, le=180)] = None,
    photo_taken_at: Annotated[datetime | None, Form()] = None,
    pin_lat: Annotated[float | None, Form(ge=-90, le=90)] = None,
    pin_lng: Annotated[float | None, Form(ge=-180, le=180)] = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> EvidenceOut:
    if user.is_demo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Demo accounts can't upload photos.")
    ratelimit.enforce(db, "upload", str(user.id), get_settings().upload_rate_limit, 3600)
    raw = file.file.read(get_settings().max_upload_bytes + 1)
    try:
        evidence = service.store_evidence(
            db,
            user,
            raw,
            photo_lat=photo_lat,
            photo_lng=photo_lng,
            photo_taken_at=photo_taken_at,
            pin_lat=pin_lat,
            pin_lng=pin_lng,
        )
    except service.ReportRejectedError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None
    return evidence_out(evidence)


@router.get("/media/{evidence_id}", response_class=Response)
def media(
    evidence_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
) -> Response:
    evidence = db.get(Evidence, evidence_id)
    if evidence is None or not service.can_view_evidence(db, user, evidence):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found.")
    data = get_storage().get(evidence.storage_key)
    return Response(
        content=data,
        media_type=evidence.media_type,
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@router.get("/me/reports", response_model=list[MyReportOut])
def my_reports(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> list[MyReportOut]:
    return [
        MyReportOut(
            id=r.id,
            issue_id=i.id,
            issue_ref=i.ref,
            issue_title=i.title,
            issue_status=i.status.value,
            observation_type=r.observation_type.value,
            description=r.description,
            moderation_state=r.moderation_state.value,
            moderation_reason=r.moderation_reason,
            appealed=r.appealed_at is not None,
            appeal_outcome=r.appeal_outcome,
            created_at=r.created_at,
        )
        for r, i in service.my_reports(db, user)
    ]
