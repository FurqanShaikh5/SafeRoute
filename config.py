from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = BASE_DIR / "uploads"
MODEL_DIR = BASE_DIR / "models"
ASSETS_DIR = BASE_DIR / "assets"
DB_PATH = DATA_DIR / "saferoute.db"
GEOCODING_CACHE_PATH = DATA_DIR / "geocoding_cache.json"

APP_NAME = "SafeRoute"
APP_SUBTITLE = "Pedestrian Accessibility Intelligence"

# Illustrative default demo centre (central Bhopal). Replace with your chosen locality.
LOCALITY_NAME = "Demo Locality"
MAP_CENTER_LAT = 23.2599
MAP_CENTER_LON = 77.4126
MAP_ZOOM = 15

DUPLICATE_RADIUS_METERS = 50
DUPLICATE_SIMILARITY_THRESHOLD = 0.75

# Journey Planner settings. Place lookups and routing are user-triggered online services.
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
ROUTING_FOOT_URL = "https://routing.openstreetmap.de/routed-foot/route/v1/driving"
ROUTE_OBSTACLE_CORRIDOR_M = 40
ROUTE_PROFILE_IMPACT_MIN = 3
CATEGORY_MATCH_THRESHOLD = 0.22

OBSTACLE_CATEGORIES = [
    "Blocked footpath",
    "Uneven pavement",
    "Stairs without ramp",
    "Missing or blocked ramp",
    "Missing tactile paving",
    "Debris and obstruction",
    "Poor lighting",
    "Unsafe crossing",
]

PROFILES = {
    "General pedestrians": "general",
    "Wheelchair users": "wheelchair",
    "Visually impaired pedestrians": "visual",
    "Elderly pedestrians": "elderly",
}

IMPACT_MATRIX = {
    "Blocked footpath": {"general": 4, "wheelchair": 5, "visual": 5, "elderly": 4},
    "Uneven pavement": {"general": 4, "wheelchair": 5, "visual": 4, "elderly": 5},
    "Stairs without ramp": {"general": 3, "wheelchair": 5, "visual": 4, "elderly": 4},
    "Missing or blocked ramp": {"general": 3, "wheelchair": 5, "visual": 3, "elderly": 5},
    "Missing tactile paving": {"general": 2, "wheelchair": 1, "visual": 5, "elderly": 2},
    "Debris and obstruction": {"general": 4, "wheelchair": 4, "visual": 4, "elderly": 4},
    "Poor lighting": {"general": 3, "wheelchair": 2, "visual": 4, "elderly": 4},
    "Unsafe crossing": {"general": 5, "wheelchair": 5, "visual": 5, "elderly": 5},
}

STATUS_OPTIONS = ["Unverified", "Reviewed", "Resolved"]
PRIORITY_LEVELS = ["Low", "Medium", "High", "Very High"]

for directory in (DATA_DIR, UPLOAD_DIR, MODEL_DIR, ASSETS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
