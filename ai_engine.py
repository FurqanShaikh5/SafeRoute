"""Lightweight semantic category suggestion and duplicate detection.

Sentence Transformers is optional. If unavailable, this module falls back to
scikit-learn TF-IDF; if scikit-learn is unavailable too, a small lexical cosine
implementation keeps the prototype usable.
"""
import math
import re
from functools import lru_cache
from pathlib import Path

from config import (
    CATEGORY_MATCH_THRESHOLD,
    DUPLICATE_RADIUS_METERS,
    DUPLICATE_SIMILARITY_THRESHOLD,
    MODEL_DIR,
    OBSTACLE_CATEGORIES,
)
from utils import haversine_meters

CATEGORY_EXAMPLES = {
    "Blocked footpath": [
        "The pedestrian footpath is blocked and people cannot pass.",
        "Construction material is obstructing the walkway.",
        "A parked vehicle is blocking the sidewalk.",
    ],
    "Uneven pavement": [
        "The pavement is broken, cracked or uneven.",
        "The footpath surface has holes and damaged sections.",
        "Walking surface is rough and difficult to cross.",
    ],
    "Stairs without ramp": [
        "There are stairs but no ramp alternative.",
        "Steps prevent wheelchair access to the entrance.",
        "A staircase is the only way to reach the footpath or building.",
    ],
    "Missing or blocked ramp": [
        "The wheelchair ramp is missing or obstructed.",
        "The curb ramp is blocked and cannot be used.",
        "There is no usable ramp at the kerb.",
    ],
    "Missing tactile paving": [
        "Tactile paving for blind pedestrians is missing or damaged.",
        "The guiding tactile surface is absent near the crossing.",
        "Warning paving cannot be found on the footpath.",
    ],
    "Debris and obstruction": [
        "Garbage, rubble or debris is lying on the walkway.",
        "Objects are scattered across the pedestrian path.",
        "Building waste is obstructing the pedestrian area.",
    ],
    "Poor lighting": [
        "The pedestrian path is very dark due to broken streetlights.",
        "There is insufficient lighting along the walkway at night.",
        "Street lights are not working near the crossing.",
    ],
    "Unsafe crossing": [
        "The pedestrian crossing is unsafe or difficult to use.",
        "Vehicles make it dangerous to cross the road.",
        "The crossing markings are missing or the crossing is obstructed.",
    ],
}


def _tokens(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


def _manual_vector(text):
    tokens = _tokens(text)
    counts = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    norm = math.sqrt(sum(value * value for value in counts.values())) or 1.0
    return {key: value / norm for key, value in counts.items()}


def _manual_cosine(a, b):
    va, vb = _manual_vector(a), _manual_vector(b)
    if not va or not vb:
        return 0.0
    return float(sum(value * vb.get(key, 0.0) for key, value in va.items()))


class ObstacleAI:
    def __init__(self, model_dir: Path = MODEL_DIR, prefer_transformer=True):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.prefer_transformer = prefer_transformer
        self._backend = None
        self._model = None
        self._category_vectors = None
        self._tfidf = None
        self._category_matrix = None
        self._initialize_backend()

    @property
    def backend_name(self):
        return self._backend or "lexical fallback"

    def _initialize_backend(self):
        if self.prefer_transformer:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(
                    "sentence-transformers/all-MiniLM-L6-v2",
                    cache_folder=str(self.model_dir),
                    device="cpu",
                )
                prototypes = [" ".join(CATEGORY_EXAMPLES[cat]) for cat in OBSTACLE_CATEGORIES]
                self._category_vectors = self._model.encode(prototypes, normalize_embeddings=True)
                self._backend = "Sentence Transformers"
                return
            except Exception:
                self._model = None
                self._category_vectors = None
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
            prototypes = [" ".join(CATEGORY_EXAMPLES[cat]) for cat in OBSTACLE_CATEGORIES]
            self._tfidf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            self._category_matrix = self._tfidf.fit_transform(prototypes)
            self._cosine_similarity = cosine_similarity
            self._backend = "TF-IDF fallback"
        except Exception:
            self._backend = "Lexical fallback"

    def _similarities(self, text, references):
        if self._model is not None:
            query = self._model.encode([text], normalize_embeddings=True)[0]
            import numpy as np
            matrix = self._model.encode(references, normalize_embeddings=True)
            return (matrix @ query).tolist()
        if self._tfidf is not None:
            query = self._tfidf.transform([text])
            ref = self._tfidf.transform(references)
            return self._cosine_similarity(query, ref).ravel().tolist()
        return [_manual_cosine(text, ref) for ref in references]

    def suggest_category(self, description):
        text = str(description or "").strip()
        if not text:
            return {"category": None, "score": 0.0, "uncertain": True, "backend": self.backend_name}
        examples = [" ".join(CATEGORY_EXAMPLES[cat]) for cat in OBSTACLE_CATEGORIES]
        scores = self._similarities(text, examples)
        best_index = max(range(len(scores)), key=lambda i: scores[i])
        score = float(scores[best_index])
        threshold = 0.12 if self.backend_name != "Sentence Transformers" else CATEGORY_MATCH_THRESHOLD
        return {
            "category": OBSTACLE_CATEGORIES[best_index],
            "score": max(0.0, min(1.0, score)),
            "uncertain": score < threshold,
            "backend": self.backend_name,
        }

    def similarity(self, text_a, text_b):
        if self._model is not None:
            vectors = self._model.encode([text_a, text_b], normalize_embeddings=True)
            return float(vectors[0] @ vectors[1])
        if self._tfidf is not None:
            matrix = self._tfidf.transform([text_a, text_b])
            return float(self._cosine_similarity(matrix[0], matrix[1])[0][0])
        return _manual_cosine(text_a, text_b)

    def find_duplicate(self, description, latitude, longitude, reports):
        best = None
        for report in reports:
            if report.get("status") == "Resolved":
                continue
            if report.get("duplicate_candidate_id") is not None:
                continue
            distance = haversine_meters(latitude, longitude, report["latitude"], report["longitude"])
            if distance > DUPLICATE_RADIUS_METERS:
                continue
            score = self.similarity(description, report["description"])
            if score >= DUPLICATE_SIMILARITY_THRESHOLD and (best is None or score > best["similarity"]):
                best = {"report_id": report["id"], "similarity": float(score), "distance_m": float(distance)}
        return best


@lru_cache(maxsize=1)
def get_ai_engine():
    return ObstacleAI()
