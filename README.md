# SafeRoute

**AI-Based Pedestrian Accessibility and Obstacle Intelligence System**

SafeRoute is a local web application for reporting pedestrian accessibility barriers, suggesting obstacle categories from text, flagging possible duplicate reports, estimating impact for different pedestrian profiles, and visualizing reports on a neighbourhood map.

> SafeRoute is a prototype information and reporting tool. Its scores are heuristic estimates, not official accessibility certifications, accident predictions, or guarantees that a route is safe.

## Interface design

The interface uses a clean light workspace with a typography-led SafeRoute wordmark, icon-led sidebar navigation, and a restrained accent palette of teal, indigo, coral and lime. The Overview typography is slightly enlarged; the Manage Reports layout remains intentionally familiar.

## Features

- Four Streamlit pages: Overview, Report an obstacle, Accessibility map, Manage reports.
- Local SQLite persistence and local image storage.
- Eight obstacle categories.
- Optional pretrained `all-MiniLM-L6-v2` semantic text model.
- Automatic TF-IDF/cosine fallback if Sentence Transformers is not installed or cannot load.
- Location-aware duplicate flagging (50 m starting radius; 0.75 starting similarity threshold).
- Profile-specific accessibility impact scores for general pedestrians, wheelchair users, visually impaired pedestrians and elderly pedestrians.
- Folium map with priority markers and category/profile filters.
- Journey Planner: place-name/landmark lookup, pedestrian route display, and profile-specific obstacle warnings within a 40 m route corridor.
- Dashboard charts and report status management.
- Clearly labelled simulated demonstration reports on first run when the database is empty.

## Requirements

- Windows 10/11 or another Python-supported operating system.
- Python 3.10 or newer recommended.
- Internet connection for place lookup, pedestrian routing, OpenStreetMap basemap tiles and the optional first-time pretrained-model download. The application database and uploaded images remain local.

## Windows installation

Open PowerShell in the extracted `SafeRoute` folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Optional pretrained semantic model:

```powershell
pip install -r requirements-ai.txt
```

Run the application:

```powershell
streamlit run app.py
```

If optional AI installation or model download is unavailable, SafeRoute continues with the scikit-learn TF-IDF fallback. If the model cannot load, check the terminal for a warning; no training is performed.

## First run and demo data

On the first launch, if the database contains no reports, SafeRoute creates 14 simulated demonstration reports around the configurable map centre. Each has `is_demo=1` and is labelled as demo data in the interface. These are not real or verified observations.

To use a different demonstration locality, edit `LOCALITY_NAME`, `MAP_CENTER_LAT` and `MAP_CENTER_LON` in `config.py`. The default centre is an illustrative central Bhopal coordinate, not a claim about a surveyed area. If changing the centre after demo data already exists, remove `data/saferoute.db` before restarting to regenerate demo records.

New user-submitted reports are stored with `is_demo=0`.

## Journey Planner

The Accessibility Map page includes a Journey Planner. A user enters a starting place/landmark and destination, selects one of the four pedestrian profiles, confirms the place matches, and requests a walking route. SafeRoute uses OpenStreetMap Nominatim for user-triggered place lookup and the FOSSGIS OSRM foot-profile service for route geometry. The route is drawn on the Folium map. Active (Unverified or Reviewed) reports are compared with the route geometry; only reports whose impact-matrix value is at least 3 for the selected profile and whose nearest distance is within 40 metres are highlighted. Resolved reports are excluded.

This feature displays reported barriers near an ordinary pedestrian route; it does not calculate a barrier-avoiding or certified accessible route. The route is not recalculated around obstacles. An empty warning list does not mean the route is obstacle-free. Route searches are user-triggered rather than autocomplete. Geocoding results are cached in `data/geocoding_cache.json`; the cache is local and is not part of the SQLite reports table.

**External-service privacy and usage:** the entered place names are sent to Nominatim for lookup; the selected coordinates are sent to the FOSSGIS routing service. The routing service states that requests are saved in server logs. Avoid entering sensitive private addresses. SafeRoute uses a descriptive User-Agent, caches place results, and paces requests to respect the published public-service rate limits. Nominatim and FOSSGIS usage policies may change. See the links in the Bibliography.

## Local data locations

- SQLite database: `data/saferoute.db`
- Place lookup cache: `data/geocoding_cache.json` (local landmark query results)
- Uploaded photographs: `uploads/`
- Optional model cache: `models/`
- Custom CSS theme: `assets/style.css`

No report text, coordinates, or uploaded images are sent to an AI API. The optional model is downloaded from its model repository once and cached locally. OpenStreetMap tile requests go to the map tile provider when the map is displayed; map tile requests are separate from report storage.

## AI approach

### Category suggestions

A pretrained Sentence Transformer converts a report description and representative obstacle descriptions into embeddings. Cosine similarity ranks the categories. When Sentence Transformers is unavailable, TF-IDF vectors and cosine similarity are used. A lexical fallback is included for minimal environments.

The returned similarity is a matching score, not a calibrated probability. Users can manually choose a category.

### Duplicate flagging

SafeRoute first limits comparisons to unresolved reports within 50 metres using the Haversine distance formula. It then compares descriptions and flags a possible match when similarity is at least the configurable starting threshold of 0.75. A flag is only a review suggestion: reports are never merged automatically.

### Accessibility priority heuristic

For each pedestrian profile:

`P = 20 × (0.4S + 0.4I + 0.2E)`

- `S`: user-selected severity from 1 to 5.
- `I`: prototype impact value from the configured matrix, 1 to 5.
- `E`: local report concentration, calculated as `min(5, 1 + nearby active non-duplicate reports within 50 m)`.

Priority bands: Low (20–39), Medium (40–59), High (60–79), Very High (80–100). The overall marker priority is the highest profile score. This is a transparent prototype heuristic. It is not a measured pedestrian exposure value or a validated safety model.

## Testing

Run the unit tests from the project folder:

```powershell
python -m unittest discover -s tests -v
```

Tests use a temporary SQLite database and do not modify the application's `data/saferoute.db`.

## Limitations

- Report categories are suggested from text, not automatically detected from photographs.
- Location coordinates are entered manually; live GPS is not included.
- The map shows submitted reports, not a complete pedestrian network.
- Journey Planner depends on public geocoding and routing services and requires internet access.
- The route service may log selected coordinates; the public geocoder receives entered place names. Avoid sensitive private addresses.
- Route warnings are limited to active reports with an impact-matrix value of at least 3 for the selected profile and located within 40 metres of the route geometry.
- The calculated route is an ordinary pedestrian route. SafeRoute does not reroute around reported barriers or certify the route as accessible.
- Basemap tiles need an internet connection.
- Demo records are simulated and must not be presented as real observations.
- A location without reports cannot be assumed to be accessible.
- There is no automatic obstacle-avoiding route planning or turn-by-turn navigation.
- The accessibility matrix and priority formula are prototype assumptions that should be reviewed with people with relevant lived experience and accessibility expertise before real-world operational use.

## Project structure

```text
SafeRoute/
├── app.py
├── config.py
├── database.py
├── ai_engine.py
├── accessibility.py
├── map_view.py
├── dashboard.py
├── sample_data.py
├── utils.py
├── requirements.txt
├── requirements-ai.txt
├── assets/
│   ├── style.css
├── data/
├── uploads/
├── models/
├── tests/
│   └── test_core.py
├── PROJECT_REPORT.md
└── VIVA_NOTES.md
```


## Visual theme

SafeRoute uses a premium navy/teal interface with visible indigo, coral and lime accents across the sidebar, navigation, dashboard cards, charts and map priority legend. The sidebar uses a typography-only SafeRoute wordmark; no logo mark is displayed.
