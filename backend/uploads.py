"""What a phone may send us: one film for each request, and small pictures."""

import shutil

from fastapi import HTTPException, Request

import storage

MAX_VIDEO = 90 * 1024 * 1024  # bytes
KEEP_FREE = 500 * 1024 * 1024  # bytes of the disk that films never take, because the database needs them
MAX_PICTURE = 200_000  # letters
PICTURE_START = "data:image/jpeg;base64,"
VIDEO_TYPES = {"video/webm": ".webm", "video/mp4": ".mp4"}


async def receive_video(request: Request, number: int):
    """Saves the film of a request while it arrives."""
    kind = VIDEO_TYPES.get(request.headers.get("content-type", "").split(";")[0])
    if kind is None:
        raise HTTPException(400, "This video can't be saved.")
    if shutil.disk_usage(storage.videos()).free < KEEP_FREE:
        raise HTTPException(507, "We can't save films right now.")
    path, size = storage.videos() / f"{number}{kind}", 0
    part = path.with_suffix(".part")  # until all of it is here, so a lost connection doesn't ruin an earlier film
    try:
        with part.open("wb") as file:
            async for piece in request.stream():
                size += len(piece)
                if size > MAX_VIDEO:
                    raise HTTPException(413, "The video is too large.")
                file.write(piece)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    storage.update_request(number, video=path.name)
