LLA → AES Multi-Ground Station Tracker & Converter
========================================================================

An advanced, dark-themed desktop utility built with Python and PyQt5 designed to dynamically process, map, and analyze aerospace flight trajectories[cite: 3]. It translates Geodetic Coordinates (Latitude, Longitude, Altitude - LLA) into local spherical tracking coordinates (Azimuth, Elevation, Slant Range - AES) simultaneously relative to an arbitrary array of multiple ground stations[cite: 3].

------------------------------------------------------------------------
Features
------------------------------------------------------------------------
1. Multi-Station Processing Infrastructure
   - Dynamically scale configurations up to 20 concurrent ground tracking stations[cite: 3].
   - Add, configure, modify, or eliminate custom station cards on the fly via an intuitive collapsible panel[cite: 3].
   - Unique color hue assignment per ground station to seamlessly track mixed variables across complex data layouts[cite: 3].

2. Highly Responsive Telemetry Spreadsheet Ingestion
   - Built-in data ingestion engine reads flat CSV data and structured Excel workbooks effortlessly[cite: 3].
   - Dynamic smart column headers mapping: Automated header heuristics pre-select matching epoch time, horizontal geodetic coordinates, and elevation/altitudes[cite: 3].
   - Integrated optional timeline boundaries to process specific time-window frames[cite: 3].

3. Analytics Dashboard & Spatial Summary Matrix
   - Real-time stat card overview monitors cumulative dataset points, station metrics, azimuth spreads, slant range limits, and percentage thresholds[cite: 3].
   - Dedicated conditional styling highlights safe tracking horizons vs sub-horizon line-of-sight bounds (e.g., green indicators for optimal elevation, yellow for partial visibility, red for below-horizon status)[cite: 3].
   - Flexible table filters segment trajectories based on independent stations or target elevation ceilings[cite: 3].

4. Interactive GIS Geospatial Trajectory Map
   - Features an operational Leaflet engine interface driven through QtWebEngine[cite: 3].
   - Displays real-time coordinate locations highlighting dynamic milestones along the trajectory map, along with precise station positions[cite: 3].

5. Professional Multi-Sheet Report Exporting
   - Direct output file generation into organized CSV logging matrices[cite: 3].
   - Advanced multi-sheet Excel compilation: Generates a unified overview sheet for all stations alongside independent individual breakdown logs per designated range[cite: 3].

------------------------------------------------------------------------
Mathematical Framework
------------------------------------------------------------------------
- Ellipsoidal Reference System (WGS-84):
  * Semi-major Axis (A) = 6,378,137.0 meters[cite: 3]
  * Eccentricity squared (E2) = 0.00669437999014[cite: 3]
- Transformation Sequence: 
  * Geodetic Coordinates ($LLA$) ──> Earth-Centered, Earth-Fixed ($ECEF$) ──> Local Tangent Plane Topocentric coordinates ($ENU$) ──> Spherical Range ($AES$)[cite: 3].

------------------------------------------------------------------------
Prerequisites & Setup
------------------------------------------------------------------------
Ensure you are using Python 3.7 or newer. Install all execution dependencies by copying the terminal instruction below:

  pip install PyQt5 pandas openpyxl

*Optional Map Component: To enable live geographic interactive tracking maps, install the supplementary library:*

  pip install PyQtWebEngine

------------------------------------------------------------------------
How to Run
------------------------------------------------------------------------
Execute the main runtime directly from your workspace shell:

  python LLA_AES_conversion.py

------------------------------------------------------------------------
Operational Guide
------------------------------------------------------------------------
1. Load File: Click "Browse" inside the Data Source bracket, select your target dataset sheet, and click "Load File"[cite: 3].
2. Align Variables: Verify that the column dropdown parameters match your telemetry attributes (Time, Lat, Lon, Alt)[cite: 3].
3. Anchor Stations: Click "＋ Add Ground Station" as needed to scale tracking anchors. Provide exact latitude, longitude, and elevation indices[cite: 3].
4. Run Transformation: Click the "▶ CONVERT ALL STATIONS" button to run background parallel math threads[cite: 3].
5. Filter & Export: Isolate parameters in the Results panel or visually analyze the path on the Trajectory Map[cite: 3]. Click "⬇ CSV" or "⬇ Excel" to save local structural records[cite: 3].

------------------------------------------------------------------------
License
------------------------------------------------------------------------
This utility is open-source and structured for aerospace systems engineering, missile flight tracking, telemetry logging, and predictive orbital simulation passes.
