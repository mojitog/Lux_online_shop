from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image

PHOTO_MAX_BYTES = 5 * 1024 * 1024
PHOTO_MEDIA_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def read_product_photo(photo: UploadFile) -> tuple[bytes, str]:
    content = photo.file.read(PHOTO_MAX_BYTES + 1)
    if len(content) > PHOTO_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Photo must be 5 MB or smaller")

    try:
        with Image.open(BytesIO(content), formats=list(PHOTO_MEDIA_TYPES)) as image:
            if image.width * image.height > 20_000_000 or getattr(image, "is_animated", False):
                raise HTTPException(status_code=422, detail="Use a still photo of up to 20 megapixels")
            image.load()
            return content, PHOTO_MEDIA_TYPES[image.format]
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(status_code=415, detail="Upload a valid JPEG, PNG, or WebP photo") from None
