# SafeRoute — Viva Notes

## 1. Project in one minute

SafeRoute is an AI-based pedestrian accessibility and obstacle intelligence prototype. Users submit descriptions, optional photographs and coordinates of barriers such as blocked footpaths, uneven pavement, missing ramps, tactile paving issues, debris, poor lighting and unsafe crossings. A text model suggests a category and flags possible duplicate reports. A rule-based impact matrix estimates how the obstacle may affect different pedestrian profiles. Reports are stored locally in SQLite and shown on an interactive map and dashboard.

## 2. Main modules

1. **Overview:** report statistics, charts and high-priority reports.
2. **Report an obstacle:** description, optional image, category, severity and location.
3. **Accessibility map:** geographically displays reported barriers and filters them.
4. **Manage reports:** review, filter, sort and update report status.
5. **Journey Planner (inside Accessibility Map):** enter place names/landmarks, select a pedestrian profile, view a foot route and see relevant active obstacle reports within a 40 m corridor.

## 3. What does the Journey Planner do?

The user enters a start and destination as public place names or landmarks. SafeRoute uses OpenStreetMap Nominatim for a user-triggered place lookup, then the FOSSGIS OSRM foot-profile service to obtain pedestrian route geometry. The route is drawn on the map. SafeRoute checks active (Unverified or Reviewed) obstacle reports and shows only those within 40 metres of the route whose impact-matrix value is at least 3 for the selected pedestrian profile. Resolved reports are excluded. The route is not rerouted around obstacles and is not certified as accessible.

## 4. Why is this an AI project?

The system uses natural language processing and semantic similarity to suggest obstacle categories and find reports with similar meanings even when wording differs. The profile-specific priority calculation is a custom rule-based algorithm, not machine learning.

## 5. What is Sentence Transformers?

Sentence Transformers is a library that converts sentences into dense numerical vectors called embeddings. Sentences with similar meanings are expected to have vectors that are close in the embedding space. SafeRoute optionally uses `all-MiniLM-L6-v2` to compare obstacle descriptions and category examples.

## 6. What is TF-IDF?

TF-IDF means Term Frequency–Inverse Document Frequency. It represents text using word-based numerical weights. Words frequent in one document but less common across the document collection receive higher weights. SafeRoute uses TF-IDF as a lightweight fallback when the pretrained sentence model is unavailable.

## 7. What is cosine similarity?

Cosine similarity compares the angle between two vectors. A value closer to 1 indicates a more similar direction; a value near 0 indicates little shared direction. It is used for category matching and potential duplicate detection. It is not automatically a probability.

## 8. What is the Haversine formula?

The Haversine formula calculates the great-circle distance between two points using latitude and longitude on a sphere. SafeRoute uses it to check whether reports are within the configured 50-metre duplicate-search radius.

## 9. How does duplicate detection work?

The system first filters unresolved reports by geographic distance. For nearby reports, it compares descriptions using the selected similarity backend. If the similarity is at least the configured starting threshold of 0.75, it flags a possible duplicate. It does not automatically merge reports because different obstacles can be close together.

## 10. Explain the accessibility score

`P = 20 × (0.4S + 0.4I + 0.2E)`

- S: user-selected severity, from 1 to 5.
- I: profile-specific impact matrix value, from 1 to 5.
- E: local report concentration, capped at 5.

The formula is a transparent heuristic to support review. It is not an official safety score or an accident prediction.

## 11. Why use four pedestrian profiles?

A single obstacle can affect people differently. For example, missing tactile paving can have a greater impact on visually impaired pedestrians, while stairs without a ramp can have a particularly high impact on wheelchair users. Separate profile scores represent this difference.

## 12. Why SQLite?

SQLite is a lightweight relational database included with Python. It does not require a separate database server and is sufficient for a local university prototype. It stores reports and their metadata persistently between application runs.

## 13. Why Streamlit?

Streamlit allows a Python developer to create an interactive web application without building a separate JavaScript frontend. It supports forms, file uploads, tables, charts and page controls.

## 14. Why Folium?

Folium provides Python tools for creating interactive Leaflet maps. SafeRoute uses it to display obstacle markers and popups based on stored coordinates.

## 15. Does the project train a model?

No. It uses an optional pretrained sentence-embedding model. If that model is not installed or cannot be downloaded, it uses TF-IDF and cosine similarity. No custom neural network is trained.

## 16. Does the AI analyse uploaded photographs?

No. Photographs are stored locally as supporting evidence. The current category suggestion uses the written description. Image recognition is outside the current scope.

## 17. Are all reports real?

No. On a fresh database, the application creates simulated demonstration records around a configurable map centre. They are marked as demo data and must not be presented as real or verified observations.

## 18. Does SafeRoute provide safe route navigation?

No. Journey Planner displays an ordinary pedestrian route and nearby reported obstacles. It does not avoid those obstacles, guarantee that unreported streets are accessible or certify a route as suitable for a particular user.

## 19. How is privacy handled?

Reports, database records and uploaded photographs are stored locally. No paid cloud AI API is used. If the optional pretrained model is downloaded, it is cached locally. Online basemap tiles are requested from the map tile provider when viewing the map.

## 20. What are the main limitations?

Text-only category suggestions, possible false duplicate flags, manually entered coordinates, a heuristic impact matrix, incomplete community coverage and no route planning.

## 21. What can be improved later?

The system could be extended with validated accessibility criteria, image-based recognition, GPS submissions, community verification, better pedestrian network data and accessibility-aware route planning.

## 22. Likely short viva questions

**Q: Which services are used for route planning?**  
Nominatim performs user-triggered place-name lookup, while the FOSSGIS OSRM foot-profile service returns pedestrian route geometry.

**Q: Why is the 40-metre corridor used?**  
It is a configurable prototype proximity threshold used to find reports close to the route line. It is not a validated accessibility boundary.

**Q: How are obstacles selected for a pedestrian profile?**  
Only active reports with an impact-matrix value of at least 3 for the selected profile and a route distance within 40 metres are displayed.

**Q: Does the planner reroute around a barrier?**  
No. It displays an ordinary pedestrian route and flags nearby known reports. It does not calculate an alternative route.

**Q: What is an embedding?**  
A numerical vector representation of text that captures semantic information.

**Q: Why not use keyword matching only?**  
Semantic embeddings can identify related meanings even when users use different words. TF-IDF is retained as a fallback.

**Q: Why do you check distance before semantic similarity?**  
It reduces unnecessary comparisons and avoids flagging semantically similar reports from far-apart locations as duplicates.

**Q: Why are reports not automatically merged?**  
A similarity match is only a candidate. Human review is needed to avoid combining separate obstacles.

**Q: Why is severity entered by the user?**  
The current prototype does not estimate physical severity from images, so it asks the reporter to provide an initial rating.

**Q: What does a resolved report mean?**  
An administrator has marked it resolved. The status is not independently verified by an external authority.

**Q: What is the purpose of the dashboard?**  
It summarizes stored reports so users can see categories, statuses, priority estimates and profile impacts.

**Q: Does a blank map area mean the route is accessible?**  
No. It only means no obstacle report is currently displayed for that area.

**Q: What happens if the model download fails?**  
The application falls back to TF-IDF and cosine similarity, so core functions remain available.

**Q: Why is SQLite suitable?**  
It is lightweight, local, persistent and does not require a database server.
