from config import MAP_CENTER_LAT, MAP_CENTER_LON
from database import count_reports, insert_report

SAMPLE_REPORTS = [
    ("Construction boards are blocking the pedestrian footpath outside the market.", "Blocked footpath", 5, -0.00035, 0.00020, "Sample: Market Road", "Unverified"),
    ("Building material is obstructing the walkway near the market entrance.", "Blocked footpath", 4, -0.00025, 0.00024, "Sample: Market Road North", "Unverified"),
    ("Several slabs on the pavement are cracked and uneven.", "Uneven pavement", 4, 0.00045, 0.00030, "Sample: Central Lane", "Reviewed"),
    ("Only stairs are available and there is no ramp at the public building.", "Stairs without ramp", 5, 0.00070, -0.00020, "Sample: Public Building", "Unverified"),
    ("The kerb ramp is blocked by a parked two-wheeler.", "Missing or blocked ramp", 4, -0.00065, -0.00015, "Sample: Bus Stop", "Reviewed"),
    ("Tactile paving is missing near the pedestrian crossing.", "Missing tactile paving", 4, 0.00020, -0.00075, "Sample: Crossing A", "Unverified"),
    ("Loose rubble and garbage are spread across the footpath.", "Debris and obstruction", 3, -0.00080, 0.00065, "Sample: Residential Street", "Resolved"),
    ("Street lights are not working along this dark pedestrian path.", "Poor lighting", 3, 0.00090, 0.00070, "Sample: Park Lane", "Unverified"),
    ("Vehicles move quickly and the pedestrian crossing is unsafe.", "Unsafe crossing", 5, -0.00010, -0.00100, "Sample: Main Road", "Reviewed"),
    ("The footpath surface has deep cracks and is difficult to walk on.", "Uneven pavement", 3, 0.00105, -0.00045, "Sample: School Road", "Unverified"),
    ("A pile of construction debris blocks part of the walking route.", "Debris and obstruction", 4, -0.00100, -0.00060, "Sample: Lane 4", "Unverified"),
    ("There is no accessible ramp at the raised entrance.", "Missing or blocked ramp", 5, 0.00055, 0.00105, "Sample: Community Hall", "Reviewed"),
    ("The pavement is uneven and has loose broken sections.", "Uneven pavement", 4, 0.00120, 0.00080, "Sample: East Lane", "Unverified"),
    ("The crossing markings are faded and vehicles do not slow down.", "Unsafe crossing", 4, -0.00120, 0.00015, "Sample: Junction B", "Unverified"),
]


def seed_demo_data(db_path=None):
    if count_reports(db_path) > 0:
        return 0
    inserted = 0
    for description, category, severity, dlat, dlon, label, status in SAMPLE_REPORTS:
        insert_report({
            "description": description,
            "category": category,
            "suggested_category": category,
            "similarity_score": None,
            "severity": severity,
            "latitude": MAP_CENTER_LAT + dlat,
            "longitude": MAP_CENTER_LON + dlon,
            "location_label": label,
            "image_path": None,
            "status": status,
            "duplicate_candidate_id": None,
            "duplicate_similarity": None,
            "is_demo": 1,
        }, db_path=db_path)
        inserted += 1
    return inserted
