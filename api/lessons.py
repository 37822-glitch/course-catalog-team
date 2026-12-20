"""REST endpoints for lessons, private videos and progress."""

import anyio
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

import lesson_service as lessons
import services
import video
from auth import AdminUser, CurrentUser, OptionalUser, SessionDep
from config import settings
from lesson_service import Completion, LessonDetails, LessonIn, LessonSummary
from problem import responses
from schemas import PositiveID, ProgressOut

router = APIRouter(tags=["Lessons"])
video_types = {
    media_type: {"schema": {"type": "string", "format": "binary"}}
    for media_type in ("video/mp4", "video/webm")
}


@router.get(
    "/courses/{id}/lessons",
    response_model=list[LessonDetails | LessonSummary],
    responses=responses(401, 404),
)
def list_lessons(id: str, db: SessionDep, user: OptionalUser):
    """List published lessons in order. Administrators also see drafts."""
    return lessons.list_lessons(db, id, user)


@router.post(
    "/courses/{id}/lessons",
    status_code=201,
    response_model=LessonDetails,
    responses=responses(401, 403, 404, 422),
)
def create_lesson(id: str, body: LessonIn, db: SessionDep, user: AdminUser):
    """Create a draft. Upload its video separately to publish it."""
    return lessons.create(db, id, body)


@router.get(
    "/lessons/{id}",
    response_model=LessonDetails,
    responses=responses(401, 403, 404, 422),
)
def get_lesson(id: PositiveID, db: SessionDep, user: CurrentUser):
    """Read an enrolled lesson or signed-in preview."""
    return lessons.accessible_lesson(db, id, user)


@router.put(
    "/lessons/{id}",
    response_model=LessonDetails,
    responses=responses(401, 403, 404, 422),
)
def update_lesson(id: PositiveID, body: LessonIn, db: SessionDep, user: AdminUser):
    """Edit lesson details, order or preview status."""
    return lessons.edit(db, id, body)


@router.delete(
    "/lessons/{id}", status_code=204, responses=responses(401, 403, 404, 422)
)
def delete_lesson(id: PositiveID, db: SessionDep, user: AdminUser) -> None:
    """Delete a lesson, its video and all completion marks."""
    lessons.remove(db, id)


@router.put(
    "/lessons/{id}/video",
    response_model=LessonDetails,
    responses=responses(401, 403, 404, 413, 415, 422),
    openapi_extra={"requestBody": {"required": True, "content": video_types}},
)
async def upload_video(
    id: PositiveID, request: Request, db: SessionDep, user: AdminUser
):
    """Upload raw MP4 or WebM bytes. Existing media is replaced only after commit."""
    await anyio.to_thread.run_sync(lessons.check_upload_target, db, id)
    limit = settings.max_video_mb * 1024 * 1024
    length = request.headers.get("content-length")
    if length and length.isdigit() and (len(length) > 20 or int(length) > limit):
        raise video.too_large()
    upload = await video.stage_upload(request.stream(), settings.video_dir, limit)
    with anyio.CancelScope(shield=True):
        return await anyio.to_thread.run_sync(lessons.replace_video, db, id, upload)


@router.get(
    "/lessons/{id}/video",
    response_class=StreamingResponse,
    responses={
        200: {"description": "Full video", "content": video_types},
        206: {"description": "Single byte range", "content": video_types},
        **responses(401, 403, 404, 416, 422),
    },
)
def stream_video(id: PositiveID, request: Request, db: SessionDep, user: CurrentUser):
    """Stream a private video, optionally seeking via a single Range header."""
    lesson = lessons.accessible_lesson(db, id, user, lock=True)
    size = lesson.video_size
    if not size:
        raise services.ServiceError(
            "VIDEO_NOT_FOUND", "No video available for this lesson."
        )
    header = request.headers.get("range")
    start, end = video.byte_range(header, size)
    length = end - start + 1
    media_type = f"video/{lesson.video_type}"
    file = video.open_video(lesson.video_key, id)
    try:
        # Open before releasing the lock. In-flight readers survive a replacement.
        db.commit()
    except Exception:
        file.close()
        raise
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Cache-Control": "private",
        "X-Content-Type-Options": "nosniff",
    }
    if header is not None:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(
        video.read_part(file, start, length),
        status_code=206 if header is not None else 200,
        media_type=media_type,
        headers=headers,
        background=BackgroundTask(file.close),
    )


@router.put(
    "/lessons/{id}/progress",
    response_model=ProgressOut,
    responses=responses(401, 403, 404, 422),
)
def mark_lesson(id: PositiveID, body: Completion, db: SessionDep, user: CurrentUser):
    """Mark or unmark an enrolled lesson and return updated progress."""
    return lessons.mark(db, id, user, body.completed)


@router.get(
    "/courses/{id}/progress", response_model=ProgressOut, responses=responses(401, 404)
)
def course_progress(id: str, db: SessionDep, user: CurrentUser):
    """Read current progress. Unenrolled users see zero totals."""
    return services.progress(db, user.student_id, id)
