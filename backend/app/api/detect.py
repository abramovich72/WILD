import asyncio
import json
import math
from datetime import datetime
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from .. import db
from ..db import get_session
from ..models.media import Detection, MediaItem, Project
from ..services import jobs
from ..services.species_names import HEBREW, display_name

router = APIRouter(prefix="/api")

ACTIVE = ("queued", "running")


class DetectIn(BaseModel):
    media_ids: list[int] | None = None
    force: bool = False
    keep_corrections: bool = True


class DetectionPatch(BaseModel):
    species: str | None = Field(default=None, min_length=1, max_length=120)
    start_time: float | None = None
    end_time: float | None = None


class ManualDetectionIn(BaseModel):
    species: str = Field(min_length=1, max_length=120)
    start_time: float | None = None
    end_time: float | None = None


def _detection_out(d: Detection) -> dict:
    return {
        **d.model_dump(),
        "display": display_name(d.species),
    }


def _validate_times(
    media: MediaItem,
    start_time: float | None,
    end_time: float | None,
    *,
    required: bool,
) -> None:
    if media.kind == "image":
        if start_time is not None or end_time is not None:
            raise HTTPException(422, "Image detections cannot have times")
        return
    if start_time is None or end_time is None:
        if required:
            raise HTTPException(422, "Video detections require start and end times")
        return
    if not math.isfinite(start_time) or not math.isfinite(end_time):
        raise HTTPException(422, "Detection times must be finite")
    if start_time < 0 or end_time <= start_time:
        raise HTTPException(422, "Detection end time must be after its start time")
    if media.duration is not None and end_time > media.duration:
        raise HTTPException(422, "Detection time exceeds the media duration")


@router.get("/species")
def list_species():
    return [
        {"species": species, "display": display}
        for species, display in sorted(HEBREW.items(), key=lambda item: item[1])
    ]


@router.post("/projects/{project_id}/detect")
def start_detection(project_id: int, body: DetectIn, session: Session = Depends(get_session)):
    if not session.get(Project, project_id):
        raise HTTPException(404, "Project not found")
    q = select(MediaItem).where(MediaItem.project_id == project_id)
    if body.media_ids is not None:
        q = q.where(MediaItem.id.in_(body.media_ids))
    queued = skipped = 0
    for m in session.exec(q.order_by(MediaItem.id)).all():
        if m.detect_status in ACTIVE or (m.detect_status == "done" and not body.force):
            skipped += 1
            continue
        m.detect_status = "queued"
        m.detect_error = None
        session.add(m)
        session.commit()
        jobs.enqueue(jobs.Job(m.id, body.keep_corrections))
        queued += 1
    return {"queued": queued, "skipped": skipped}


@router.get("/projects/{project_id}/detections")
def list_detections(project_id: int, session: Session = Depends(get_session)):
    if not session.get(Project, project_id):
        raise HTTPException(404, "Project not found")
    q = (
        select(Detection)
        .join(MediaItem, Detection.media_id == MediaItem.id)
        .where(MediaItem.project_id == project_id)
        .order_by(Detection.media_id, Detection.start_time, Detection.id)
    )
    return [_detection_out(d) for d in session.exec(q).all()]


@router.post("/media/{media_id}/detections", status_code=201)
def create_manual_detection(
    media_id: int, body: ManualDetectionIn, session: Session = Depends(get_session)
):
    media = session.get(MediaItem, media_id)
    if not media:
        raise HTTPException(404, "Media not found")
    species = body.species.strip()
    if not species:
        raise HTTPException(422, "Species required")
    _validate_times(media, body.start_time, body.end_time, required=True)
    detection = Detection(
        media_id=media_id,
        species=species,
        confidence=0.0,
        source="manual",
        start_time=body.start_time,
        end_time=body.end_time,
    )
    session.add(detection)
    session.commit()
    session.refresh(detection)
    return _detection_out(detection)


@router.patch("/detections/{detection_id}")
def correct_detection(
    detection_id: int, body: DetectionPatch, session: Session = Depends(get_session)
):
    d = session.get(Detection, detection_id)
    if not d:
        raise HTTPException(404, "Detection not found")
    changes = body.model_fields_set
    if not changes:
        raise HTTPException(422, "No detection fields supplied")
    if "species" in changes:
        species = (body.species or "").strip()
        if not species:
            raise HTTPException(422, "Species required")
        d.species = species
    if "start_time" in changes or "end_time" in changes:
        media = session.get(MediaItem, d.media_id)
        if not media:
            raise HTTPException(404, "Media not found")
        start_time = body.start_time if "start_time" in changes else d.start_time
        end_time = body.end_time if "end_time" in changes else d.end_time
        _validate_times(media, start_time, end_time, required=True)
        d.start_time = start_time
        d.end_time = end_time
    if d.source != "manual":
        d.corrected = True
    session.add(d)
    session.commit()
    session.refresh(d)
    return _detection_out(d)


@router.delete("/detections/{detection_id}", status_code=204)
def delete_detection(detection_id: int, session: Session = Depends(get_session)):
    d = session.get(Detection, detection_id)
    if not d:
        raise HTTPException(404, "Detection not found")
    session.delete(d)
    session.commit()


def _snapshot(project_id: int) -> tuple[list[dict], bool]:
    with Session(db.engine) as s:
        items = s.exec(select(MediaItem).where(MediaItem.project_id == project_id)).all()
        snap = [
            {
                "id": m.id,
                "status": m.detect_status,
                "error": m.detect_error,
                "progress": round(jobs.PROGRESS.get(m.id, 0.0), 3)
                if m.detect_status == "running"
                else None,
            }
            for m in items
        ]
    return snap, any(i["status"] in ACTIVE for i in snap)


@router.get("/projects/{project_id}/detect/events")
async def detection_events(project_id: int):
    """SSE stream of detection status; ends with an `idle` event once nothing is running."""

    async def gen():
        last = None
        while True:
            snap, active = await asyncio.to_thread(_snapshot, project_id)
            payload = json.dumps(snap)
            if payload != last:
                yield f"data: {payload}\n\n"
                last = payload
            if not active:
                yield "event: idle\ndata: {}\n\n"
                return
            await asyncio.sleep(0.5)

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


class SummaryDetailRow(BaseModel):
    species_hebrew: str
    species_english: str
    confidence: float
    media_name: str
    media_type: str
    detection_time: str
    project: str
    duration: str | None


class SummaryAggRow(BaseModel):
    species_hebrew: str
    species_english: str
    project_count: int
    total_occurrences: int
    avg_confidence: float
    min_confidence: float
    max_confidence: float
    media_items: int
    date_range: str
    project_names: list[str]


class ProjectsSummary(BaseModel):
    details: list[SummaryDetailRow]
    summary: list[SummaryAggRow]


def _get_species_hebrew(species: str) -> str:
    return HEBREW.get(species.strip().lower(), species)


@router.get("/projects/summary")
def get_projects_summary(project_ids: str = "", session: Session = Depends(get_session)):
    """
    Get summary of detections across multiple projects.
    
    Args:
        project_ids: Comma-separated project IDs (e.g., "1,2,3")
    """
    if not project_ids.strip():
        return ProjectsSummary(details=[], summary=[])
    
    try:
        ids = [int(x.strip()) for x in project_ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(422, "Invalid project_ids format")
    
    if not ids:
        return ProjectsSummary(details=[], summary=[])
    
    # Verify all projects exist
    for pid in ids:
        if not session.get(Project, pid):
            raise HTTPException(404, f"Project {pid} not found")
    
    # Get all detections for the selected projects
    q = (
        select(Detection, MediaItem, Project)
        .join(MediaItem, Detection.media_id == MediaItem.id)
        .join(Project, MediaItem.project_id == Project.id)
        .where(MediaItem.project_id.in_(ids))
        .order_by(MediaItem.created_at.desc(), Detection.id)
    )
    
    rows = session.exec(q).all()
    
    if not rows:
        return ProjectsSummary(details=[], summary=[])
    
    # Build details table
    details: list[SummaryDetailRow] = []
    agg_data: dict[str, dict] = defaultdict(lambda: {
        "count": 0,
        "confidences": [],
        "projects": set(),
        "media_ids": set(),
        "dates": []
    })
    
    for detection, media, project in rows:
        species_en = detection.species.strip()
        species_he = _get_species_hebrew(species_en)
        
        # Format detection time
        detection_time = media.created_at.strftime("%Y-%m-%d %H:%M")
        
        # Format duration
        if media.kind == "video" and detection.start_time is not None and detection.end_time is not None:
            start_min, start_sec = divmod(int(detection.start_time), 60)
            end_min, end_sec = divmod(int(detection.end_time), 60)
            duration = f"{start_min:02d}:{start_sec:02d} - {end_min:02d}:{end_sec:02d}"
        else:
            duration = None
        
        details.append(SummaryDetailRow(
            species_hebrew=species_he,
            species_english=species_en,
            confidence=round(detection.confidence * 100, 1),
            media_name=media.filename,
            media_type=media.kind,
            detection_time=detection_time,
            project=project.name,
            duration=duration
        ))
        
        # Aggregate data
        key = species_en.lower()
        agg_data[key]["count"] += 1
        agg_data[key]["confidences"].append(detection.confidence)
        agg_data[key]["projects"].add(project.id)
        agg_data[key]["media_ids"].add(media.id)
        agg_data[key]["dates"].append(media.created_at)
        agg_data[key]["species_en"] = species_en
        agg_data[key]["species_he"] = species_he
    
    # Build summary table
    summary: list[SummaryAggRow] = []
    for species_key, data in sorted(agg_data.items()):
        if not data["dates"]:
            continue
        
        confidences = data["confidences"]
        min_conf = min(confidences) * 100
        max_conf = max(confidences) * 100
        avg_conf = sum(confidences) / len(confidences) * 100
        
        dates = sorted(data["dates"])
        date_range = f"{dates[0].strftime('%Y-%m-%d')} - {dates[-1].strftime('%Y-%m-%d')}"
        
        # Get project names
        project_names = []
        for pid in sorted(data["projects"]):
            p = session.get(Project, pid)
            if p:
                project_names.append(p.name)
        
        summary.append(SummaryAggRow(
            species_hebrew=data["species_he"],
            species_english=data["species_en"],
            project_count=len(data["projects"]),
            total_occurrences=data["count"],
            avg_confidence=round(avg_conf, 1),
            min_confidence=round(min_conf, 1),
            max_confidence=round(max_conf, 1),
            media_items=len(data["media_ids"]),
            date_range=date_range,
            project_names=project_names
        ))
    
    # Sort summary by occurrences descending
    summary.sort(key=lambda x: x.total_occurrences, reverse=True)
    
    return ProjectsSummary(details=details, summary=summary)
