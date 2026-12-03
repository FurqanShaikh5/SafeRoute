# SafeRoute: AI-Based Pedestrian Accessibility and Obstacle Intelligence System

## Abstract

SafeRoute is a neighbourhood-level pedestrian accessibility reporting and intelligence prototype. It enables users to report barriers such as blocked footpaths, uneven pavement, stairs without ramps, missing tactile paving, debris, poor lighting and unsafe crossings. The system uses natural language processing to suggest an obstacle category and identify potentially similar reports. It calculates transparent, profile-specific impact scores for general pedestrians, wheelchair users, visually impaired pedestrians and elderly pedestrians. Reports are stored locally in SQLite and visualized through an interactive map and analytics dashboard. The Accessibility Map also includes a Journey Planner: users enter place names or landmarks for a start and destination, select a pedestrian profile, and view a calculated walking route with relevant active reports highlighted within a 40-metre corridor.

The project does not train a neural network. It uses a pretrained sentence-embedding model when available and provides a TF-IDF fallback. Its accessibility scores are rule-based heuristics and are not official safety ratings.

## 1. Introduction

Pedestrian environments contain barriers that can make walking difficult or inaccessible for different groups. A damaged footpath may affect an older pedestrian differently from a person using a wheelchair or a person with visual impairment. Information about such barriers can be dispersed across informal reports and may be difficult to review geographically.

SafeRoute provides a structured way to record reported barriers, organize them, and display their potential impact. The prototype focuses on a small demonstration locality. Its Journey Planner displays an ordinary pedestrian route and highlights nearby reported barriers for a selected pedestrian profile; it does not certify accessibility or reroute around barriers.

## 2. Problem statement

Pedestrian accessibility barriers are not always captured in one structured, location-aware reporting system. Reports can use different wording for the same issue, and a general severity label alone does not express how an obstacle may affect different pedestrian groups. SafeRoute addresses this by combining report capture, text-based category suggestion, potential duplicate detection, profile-aware heuristic scoring, map visualization and a route-warning workflow that identifies relevant reports near a requested walking route.

## 3. Objectives

1. Provide a simple interface for submitting obstacle reports.
2. Store reports and image evidence locally.
3. Suggest obstacle categories from natural-language descriptions.
4. Identify possible duplicate reports using semantic similarity and geographical distance.
5. Estimate potential impact for different pedestrian profiles using a transparent matrix.
6. Display reports on an interactive neighbourhood map.
7. Provide report management and analytical summaries.

## 4. Scope

The prototype supports four pedestrian profiles: general pedestrians, wheelchair users, visually impaired pedestrians and elderly pedestrians. It supports eight categories: blocked footpath, uneven pavement, stairs without ramp, missing or blocked ramp, missing tactile paving, debris and obstruction, poor lighting, and unsafe crossing.

The prototype does not perform image-based obstacle recognition, live GPS tracking, barrier-avoiding route optimization, turn-by-turn navigation, user authentication or municipal integration. Its Journey Planner requests an ordinary pedestrian route from an external foot-routing service and overlays relevant reported obstacles; it does not guarantee accessibility.

## 5. Proposed system

The application is implemented in Python using Streamlit. It has four pages: Overview, Report an obstacle, Accessibility map and Manage reports. The reporting workflow validates the submitted details, optionally saves an image, suggests a category, checks for nearby semantically similar reports, calculates profile-specific impact scores, and writes the report to SQLite.

The map shows report markers and supports category and pedestrian-profile filters. The management page allows reports to be reviewed and their statuses updated. The dashboard summarizes report counts, categories, priority levels, profile impacts and recent reports. The Journey Planner accepts starting and ending place names or landmarks, geocodes them using a user-triggered lookup, requests a pedestrian route, and identifies active reports relevant to the selected profile within a 40-metre corridor around the route geometry.

## 6. System architecture

- **Presentation layer:** Streamlit pages, forms, tables, charts and navigation.
- **Application layer:** report validation, AI category suggestion, duplicate checking, risk scoring and analytics.
- **Data layer:** SQLite report records and local image files.
- **Map and route layer:** Folium markers and route geometry rendered inside Streamlit using Streamlit-Folium. Place names are resolved through OpenStreetMap Nominatim and pedestrian route geometry is requested from the FOSSGIS OSRM foot-profile service.

## 7. Methodology

### 7.1 Obstacle category suggestion

Representative text descriptions are maintained for each obstacle category. When the pretrained Sentence Transformer is available, it encodes the report and category descriptions into vectors. Cosine similarity is used to rank the categories. If the transformer package or model is unavailable, the system uses TF-IDF vectors and cosine similarity from scikit-learn. A small lexical fallback is also provided.

The similarity value is a relative matching score, not a calibrated probability. The user can choose a category manually, and uncertain suggestions should be reviewed.

### 7.2 Duplicate report detection

For a new report, the system checks existing unresolved reports. It first calculates geographical distance with the Haversine formula and considers reports within a configurable 50-metre radius. It then compares report descriptions using the selected text-similarity backend. A candidate is flagged when the similarity meets the configurable starting threshold of 0.75. Reports are not automatically combined; a human should review the possible match.

### 7.3 Accessibility impact scoring

A configured impact matrix assigns values from 1 to 5 for each obstacle/profile pair. The score for each profile is:

`P = 20 × (0.4S + 0.4I + 0.2E)`

where `S` is submitted severity (1–5), `I` is the matrix impact (1–5), and `E` is a local report concentration factor. `E` is calculated as the minimum of 5 and one plus the count of other active, non-duplicate reports within 50 metres.

Priority bands are Low (20–39), Medium (40–59), High (60–79) and Very High (80–100). The overall score is the highest of the four profile scores. The formula is a prototype prioritization heuristic; it is not a trained model, accident probability or an official accessibility standard.

### 7.4 Journey planning and route-obstacle matching

The Journey Planner is available within the Accessibility Map page. A user enters a starting place or landmark and a destination, then selects one of the four pedestrian profiles. After the user submits the form, SafeRoute sends each place query to OpenStreetMap Nominatim and presents up to three matching place results for confirmation. Requests are user-triggered, not autocomplete, and successful results are cached locally.

After the user confirms the place matches, SafeRoute requests route geometry from the FOSSGIS OSRM foot-profile endpoint. The returned GeoJSON line is drawn on the Folium map with distinct start and destination markers. For each active obstacle report (Unverified or Reviewed), the system calculates the shortest approximate point-to-polyline distance. It highlights a report only when its configured impact-matrix value for the selected profile is at least 3 and the report lies within 40 metres of the route. Resolved reports are excluded. Each match is shown with its report ID, category, location, distance from the route, profile impact, priority and status.

The route is a pedestrian route generated from OpenStreetMap road/path data; it is not optimized to avoid reported obstacles. A 40-metre corridor is a prototype proximity rule and does not establish that an obstacle blocks the route. The absence of matching reports does not prove that the route is accessible. Place-name queries are sent to Nominatim and selected coordinates are sent to the FOSSGIS routing server; those services are external and may log requests. The application displays this limitation and advises users to enter public landmarks rather than sensitive private addresses.

## 8. Database design

The local SQLite `reports` table stores:

- `id`: primary key.
- `description`: user-provided obstacle description.
- `category`: selected category.
- `suggested_category`: category proposed by the text engine.
- `similarity_score`: category matching score.
- `severity`: user severity from 1 to 5.
- `latitude`, `longitude`: report coordinates.
- `location_label`: nearby landmark or location name.
- `image_path`: relative path to optional local image evidence.
- `status`: Unverified, Reviewed or Resolved.
- `duplicate_candidate_id`, `duplicate_similarity`: potential duplicate reference and score.
- `is_demo`: indicates simulated sample data.
- `created_at`, `updated_at`: timestamps.

Uploaded photographs are stored under `uploads/`, not as database blobs.

## 9. Technology stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Streamlit | Web application interface |
| SQLite | Local relational database |
| Sentence Transformers | Optional pretrained semantic embeddings |
| Scikit-learn | TF-IDF fallback and cosine similarity |
| Pandas / NumPy | Data processing |
| Folium / Streamlit-Folium | Interactive map and route display |
| Requests | User-triggered geocoding and walking-route API calls |
| OpenStreetMap Nominatim | Place-name and landmark lookup |
| FOSSGIS OSRM foot profile | Pedestrian route geometry and estimates |
| Plotly | Dashboard visualizations |
| Pillow | Image validation and local image processing |

## 10. Testing approach

The project includes unit tests for database creation and insertion, coordinate validation, Haversine distance, accessibility score calculation, priority boundaries, category suggestion, duplicate detection, route-polyline distance, profile-specific route-obstacle filtering, geocoding-cache reuse and duration formatting. Tests use a temporary database so that the application database is not modified.

No accuracy or performance values are claimed in this report. Actual test output should be recorded after running the tests in the target environment.

## 11. Limitations

1. The category suggestion analyzes text, not uploaded photographs.
2. Duplicate detection is a heuristic and may generate false positives or miss duplicates.
3. The impact matrix is an initial set of assumptions, not a validated standard.
4. Report coverage depends on community submissions; no report does not mean a location is accessible.
5. Sample records are simulated and clearly labelled.
6. Map tiles require internet access in the default configuration.
7. Journey Planner depends on public geocoding and foot-routing services, so it requires an internet connection. The public providers may have rate limits, service interruptions and incomplete geographic coverage.
8. The Journey Planner displays an ordinary pedestrian route and nearby profile-relevant reports; it does not avoid known obstacles, verify footpath conditions or certify the route as accessible.
9. Route matching uses a 40-metre corridor and an impact-matrix threshold of 3. These are configurable prototype choices, not validated accessibility standards.
10. Place names and route coordinates are sent to external OpenStreetMap-related services for lookup/routing; users should avoid sensitive private addresses.

## 12. Future scope

Possible future research includes validated accessibility criteria, image-based obstacle recognition, GPS-based submissions, community verification, more detailed pedestrian network data, obstacle-aware alternative route optimization, route coverage validation and integration with local authorities. The current prototype includes route visualization and nearby-obstacle warnings only; these advanced routing enhancements remain future work.

## 13. Conclusion

SafeRoute demonstrates how a local reporting application can combine text-based AI assistance, geographical comparison, transparent rule-based accessibility scoring and map visualization. Its purpose is to organize community-reported accessibility information and support review. The Journey Planner adds a place-name-based pedestrian route display and highlights active, profile-relevant obstacle reports located within a 40-metre corridor. The prototype remains dependent on external OpenStreetMap geocoding/routing services for this route feature, while report records and image evidence are stored locally. SafeRoute does not certify route accessibility or reroute around obstacles.
