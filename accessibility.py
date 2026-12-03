from config import IMPACT_MATRIX, PROFILES
from utils import haversine_meters


def local_concentration_factor(report, reports, radius_m=50):
    count = 0
    for other in reports:
        if int(other["id"]) == int(report.get("id", -1)):
            continue
        if other.get("status") == "Resolved":
            continue
        if other.get("duplicate_candidate_id") is not None:
            continue
        distance = haversine_meters(
            report["latitude"], report["longitude"], other["latitude"], other["longitude"]
        )
        if distance <= radius_m:
            count += 1
    return min(5, 1 + count)


def calculate_profile_scores(report, reports, concentration=None):
    severity = max(1, min(5, int(report["severity"])))
    exposure = concentration if concentration is not None else local_concentration_factor(report, reports)
    profile_scores = {}
    impacts = IMPACT_MATRIX.get(report["category"], {})
    for profile_label, profile_key in PROFILES.items():
        impact = impacts.get(profile_key, 3)
        score = 20 * (0.4 * severity + 0.4 * impact + 0.2 * exposure)
        profile_scores[profile_label] = round(max(20, min(100, score)))
    overall = max(profile_scores.values(), default=20)
    return {
        "profile_scores": profile_scores,
        "overall_score": overall,
        "priority": priority_level(overall),
        "concentration_factor": exposure,
        "affected_groups": [name for name, score in profile_scores.items() if score >= 60],
    }


def priority_level(score):
    score = float(score)
    if score < 40:
        return "Low"
    if score < 60:
        return "Medium"
    if score < 80:
        return "High"
    return "Very High"
