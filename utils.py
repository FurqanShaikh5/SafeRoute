import math
import re
from pathlib import Path
from uuid import uuid4

from PIL import Image


def validate_coordinates(latitude, longitude):
    try:
        lat, lon = float(latitude), float(longitude)
    except (TypeError, ValueError):
        return False, "Enter valid numeric latitude and longitude."
    if not (-90 <= lat <= 90):
        return False, "Latitude must be between -90 and 90."
    if not (-180 <= lon <= 180):
        return False, "Longitude must be between -180 and 180."
    return True, (lat, lon)


def haversine_meters(lat1, lon1, lat2, lon2):
    radius = 6_371_000
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dlat = math.radians(float(lat2) - float(lat1))
    dlon = math.radians(float(lon2) - float(lon1))
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def save_uploaded_image(uploaded_file, upload_dir: Path):
    if uploaded_file is None:
        return None
    allowed = {"jpg", "jpeg", "png", "webp"}
    suffix = Path(uploaded_file.name).suffix.lower().lstrip(".")
    if suffix not in allowed:
        raise ValueError("Only JPG, JPEG, PNG and WEBP images are supported.")
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"report_{uuid4().hex}.jpg"
    destination = upload_dir / filename
    try:
        image = Image.open(uploaded_file)
        image.verify()
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            image.convert("RGB").save(destination, format="JPEG", quality=88)
        return str(Path("uploads") / filename)
    except Exception as exc:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise ValueError("The uploaded file is not a valid image.") from exc


def safe_text(value, max_length=1500):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:max_length]
