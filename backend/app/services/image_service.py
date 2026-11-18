import asyncio
import io
import logging
import os
from typing import Tuple

import aiofiles
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Hikvision terminals accept JPEG files up to ~200 KB.  The commonly enforced
# minimum is 80x80; older manuals recommend at least 640x480.  We keep the
# optimized image below 150 KB and never exceed the hard 200 KB device limit.
MAX_DIMENSION = 800
TARGET_FILE_SIZE_KB = 150
HARD_FILE_SIZE_KB = 200
MIN_DIMENSION = 80
JPEG_QUALITY = 85


def _encode_jpeg(image: Image.Image, quality: int) -> bytes:
    out_buf = io.BytesIO()
    image.save(out_buf, format="JPEG", quality=quality, optimize=True)
    return out_buf.getvalue()


def optimize_face_image_sync(raw_bytes: bytes) -> bytes:
    """Validate and convert an uploaded image into a device-compliant JPEG.

    Raises ``ValueError`` when the file is not a readable image or cannot be
    compressed below the device limit.  Returning the original bytes on
    failure (as the old implementation did) silently queued an upload that the
    terminal could never accept.
    """
    if not raw_bytes:
        raise ValueError("Rasm fayli bo'sh")

    try:
        image = Image.open(io.BytesIO(raw_bytes))
        image.load()
    except Exception as exc:
        raise ValueError("Rasm fayli o'qilmadi. JPEG yoki PNG yuklang.") from exc

    try:
        image = ImageOps.exif_transpose(image)

        if image.mode != "RGB":
            image = image.convert("RGB")

        width, height = image.size
        if width < MIN_DIMENSION or height < MIN_DIMENSION:
            raise ValueError(
                f"Rasm juda kichik ({width}x{height}). Kamida "
                f"{MIN_DIMENSION}x{MIN_DIMENSION} piksel kerak."
            )

        if width > MAX_DIMENSION or height > MAX_DIMENSION:
            image.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)

        compressed = _encode_jpeg(image, JPEG_QUALITY)
        if len(compressed) > TARGET_FILE_SIZE_KB * 1024:
            compressed = _encode_jpeg(image, 75)

        # Very noisy photos can still exceed the hard limit even at low
        # quality; reduce the resolution step by step.
        if len(compressed) > HARD_FILE_SIZE_KB * 1024:
            for max_dim in (640, 480):
                smaller = image.copy()
                smaller.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                compressed = _encode_jpeg(smaller, 75)
                smaller.close()
                if len(compressed) <= TARGET_FILE_SIZE_KB * 1024:
                    break

        if len(compressed) > HARD_FILE_SIZE_KB * 1024:
            raise ValueError(
                "Rasmni 200 KB dan kichik hajmga siqib bo'lmadi. "
                "Boshqa rasm yuklang."
            )

        logger.info(
            "Image optimized: %s bytes -> %s bytes (%sx%s)",
            len(raw_bytes),
            len(compressed),
            image.size[0],
            image.size[1],
        )
        return compressed
    finally:
        image.close()


async def process_and_save_member_photo(
    raw_bytes: bytes,
    member_id: str,
    target_dir: str,
) -> Tuple[bytes, str, str]:
    """Optimize raw image bytes, save them, and return (bytes, path, URL)."""
    os.makedirs(target_dir, exist_ok=True)
    # Pillow work is CPU-bound; keep it off the event loop.
    optimized_bytes = await asyncio.to_thread(optimize_face_image_sync, raw_bytes)
    filename = f"{member_id}.jpg"
    file_path = os.path.join(target_dir, filename)

    async with aiofiles.open(file_path, "wb") as f:
        await f.write(optimized_bytes)

    public_url = f"/static/photos/{filename}"
    return optimized_bytes, file_path, public_url
