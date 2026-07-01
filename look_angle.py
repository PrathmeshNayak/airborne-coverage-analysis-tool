"""
LLA → AES Converter  |  PyQt5  |  Multi Ground Station (up to N stations)
pip install PyQt5 pandas openpyxl
"""
import sys, math, threading
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFormLayout, QLabel, QLineEdit, QComboBox, QPushButton,
    QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QProgressBar, QStatusBar, QTabWidget, QMessageBox, QScrollArea,
    QSizePolicy, QTabBar, QSpinBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QColor
import json

try:
    from PyQt5.QtWebEngineWidgets import QWebEngineView
    WEBENGINE_AVAILABLE = True
except ImportError:
    WEBENGINE_AVAILABLE = False

# ── WGS-84 ──────────────────────────────────────────────────────────────────
A, E2 = 6378137.0, 0.00669437999014

def to_ecef(la, lo, h):
    la, lo = math.radians(la), math.radians(lo)
    N = A / math.sqrt(1 - E2 * math.sin(la) ** 2)
    return ((N+h)*math.cos(la)*math.cos(lo),
            (N+h)*math.cos(la)*math.sin(lo),
            (N*(1-E2)+h)*math.sin(la))

def aes(gs, tgt):
    dx, dy, dz = [t - g for t, g in zip(to_ecef(*tgt), to_ecef(*gs))]
    la, lo = math.radians(gs[0]), math.radians(gs[1])
    sl, cl, slo, clo = math.sin(la), math.cos(la), math.sin(lo), math.cos(lo)
    e = -slo*dx + clo*dy
    n = -sl*clo*dx - sl*slo*dy + cl*dz
    u =  cl*clo*dx + cl*slo*dy + sl*dz
    sr = math.sqrt(e**2 + n**2 + u**2)
    return (math.degrees(math.atan2(e, n)) % 360,
            math.degrees(math.atan2(u, math.sqrt(e**2 + n**2))),
            sr / 1000)

class Sig(QObject):
    done = pyqtSignal(object)
    err  = pyqtSignal(str)
    prog = pyqtSignal(int)

# ── Colours ──────────────────────────────────────────────────────────────────
BG     = "#0a0e1a"; PANEL  = "#111827"; CARD   = "#1a2235"; BORDER = "#1e3a5f"
ACCENT = "#00d4ff"; ACCENT2= "#0095b3"; GOLD   = "#ffc947"; TEXT   = "#e2e8f0"
SUBTEXT= "#64748b"; GREEN  = "#00ff9f"; YELLOW = "#ffc947"; RED    = "#ff4757"
HEADER = "#0d1b2e"

# Distinct hue per GS (cycles if > 10)
GS_COLORS = ["#00d4ff","#ffc947","#00ff9f","#ff6b6b","#c77dff",
             "#ff9f43","#48dbfb","#ff4757","#7bed9f","#eccc68"]

# ── Trajectory map (Leaflet) ─────────────────────────────────────────────────
MAP_HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<style>
  html, body, #map { height: 100%; margin: 0; background:#0a0e1a; }
  .legend {
    position: absolute; bottom: 24px; right: 12px; z-index: 1000;
    background: rgba(17,24,39,0.92); border: 1px solid #1e3a5f; border-radius: 8px;
    padding: 10px 14px; color: #e2e8f0; font-family: 'Segoe UI', Arial, sans-serif; font-size: 11px;
  }
  .legend-title { color:#00d4ff; font-weight:bold; letter-spacing:1px; font-size:10px; margin-bottom:6px; }
  .legend-row { display:flex; align-items:center; margin:3px 0; }
  .legend-dot { width:10px; height:10px; border-radius:50%; margin-right:8px; display:inline-block; }
  .legend-line { display:inline-block; width:14px; height:2px; background:#00d4ff; margin-right:8px; }
</style>
</head>
<body>
<div id="map"></div>
<div class="legend">
  <div class="legend-title">LEGEND</div>
  <div class="legend-row"><span class="legend-dot" style="background:#ffffff;border:2px solid #c77dff;"></span>Ground Station</div>
  <div class="legend-row"><span class="legend-line"></span>Trajectory</div>
  <div class="legend-row"><span class="legend-dot" style="background:#00ff9f;"></span>&ge;50% Acquired</div>
  <div class="legend-row"><span class="legend-dot" style="background:#ffc947;"></span>Partial</div>
  <div class="legend-row"><span class="legend-dot" style="background:#ff4757;"></span>Below Horizon</div>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
  var map = L.map('map', {zoomControl: true}).setView([20.5, 85.5], 5);

  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap, &copy; CARTO',
      subdomains: 'abcd',
      maxZoom: 19
  }).addTo(map);

  var trajPoints = __TRAJ_POINTS__;
  var stations   = __STATIONS__;

  var bounds = [];

  if (trajPoints.length > 0) {
    var latlngs = trajPoints.map(function(p){ return [p.lat, p.lon]; });
    L.polyline(latlngs, {color: '#00d4ff', weight: 3}).addTo(map);

    trajPoints.forEach(function(p){
      if (p.marker) {
        L.circleMarker([p.lat, p.lon], {
          radius: 5, color: p.color, fillColor: p.color, fillOpacity: 0.9, weight: 1
        }).addTo(map);
      }
      bounds.push([p.lat, p.lon]);
    });
  }

  stations.forEach(function(s){
    L.circleMarker([s.lat, s.lon], {
      radius: 8, color: s.color, fillColor: '#ffffff', fillOpacity: 0.9, weight: 3
    }).bindTooltip(s.name).addTo(map);
    bounds.push([s.lat, s.lon]);
  });

  if (bounds.length > 0) {
    map.fitBounds(bounds, {padding: [30, 30]});
  }
</script>
</body>
</html>
"""


SS = f"""
* {{ background:{BG}; color:{TEXT}; font-family:'Segoe UI',Arial,sans-serif; font-size:10pt; }}
#sidebar  {{ background:{PANEL}; border-right:1px solid {BORDER}; }}
QLabel#sec_title {{ color:{ACCENT}; font-size:8pt; font-weight:bold; letter-spacing:2px;
    border-bottom:1px solid {BORDER}; padding-bottom:4px; margin-bottom:2px; }}
#card {{ background:{CARD}; border:1px solid {BORDER}; border-radius:8px; padding:10px; }}
#gs_card {{ background:{CARD}; border-radius:8px; padding:10px; border:1px solid {BORDER}; }}
QLineEdit, QComboBox {{
    background:#0d1b2e; border:1px solid {BORDER}; border-radius:5px;
    padding:6px 10px; color:{TEXT}; min-height:28px; }}
QLineEdit:focus, QComboBox:focus {{ border:1px solid {ACCENT}; color:{ACCENT}; }}
QLineEdit:hover,  QComboBox:hover  {{ border:1px solid {ACCENT2}; }}
QComboBox QAbstractItemView {{ background:{CARD}; border:1px solid {BORDER};
    selection-background-color:{ACCENT2}; }}
QComboBox::drop-down {{ border:none; width:20px; }}
QPushButton {{
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #0d6efd,stop:1 #0a58ca);
    color:#fff; border:none; border-radius:6px; padding:7px 16px; font-weight:bold; }}
QPushButton:hover   {{ background:#1a7fff; }}
QPushButton:pressed {{ background:#0950a8; }}
QPushButton:disabled{{ background:#1e3a5f; color:{SUBTEXT}; }}
QPushButton#convert {{
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #00b4d8,stop:1 #0077b6);
    font-size:11pt; padding:9px; border-radius:7px; color:#000f1a; letter-spacing:1px; }}
QPushButton#convert:hover {{ background:#00d4ff; }}
QPushButton#exp {{
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #00c896,stop:1 #00a878);
    color:#001a12; }}
QPushButton#exp:hover {{ background:#00ffbe; }}
QPushButton#sec {{ background:transparent; border:1px solid {BORDER}; color:{SUBTEXT}; }}
QPushButton#sec:hover {{ border-color:{ACCENT2}; color:{TEXT}; }}
QPushButton#del {{
    background:transparent; border:1px solid #ff475744; color:#ff4757;
    border-radius:5px; padding:4px 10px; font-size:9pt; }}
QPushButton#del:hover {{ background:#ff475722; border-color:#ff4757; }}
QPushButton#add {{
    background:transparent; border:1px dashed {ACCENT2}; color:{ACCENT};
    border-radius:6px; padding:6px; font-size:10pt; }}
QPushButton#add:hover {{ background:#00d4ff18; border-style:solid; }}
QTableWidget {{
    background:{PANEL}; gridline-color:{BORDER}; border:none;
    alternate-background-color:{CARD}; selection-background-color:#003a5e; }}
QTableWidget::item {{ padding:4px 8px; border:none; }}
QTableWidget::item:selected {{ background:#003a5e; color:{ACCENT}; }}
QHeaderView::section {{
    background:{HEADER}; color:{ACCENT}; border:none;
    border-right:1px solid {BORDER}; border-bottom:2px solid {ACCENT2};
    padding:7px 10px; font-weight:bold; font-size:9pt; letter-spacing:1px; }}
QScrollBar:vertical  {{ background:{PANEL}; width:6px; border:none; }}
QScrollBar::handle:vertical {{ background:{BORDER}; border-radius:3px; min-height:20px; }}
QScrollBar::handle:vertical:hover {{ background:{ACCENT2}; }}
QProgressBar {{
    background:#0d1b2e; border:1px solid {BORDER}; border-radius:4px;
    height:6px; color:transparent; }}
QProgressBar::chunk {{
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {ACCENT2},stop:1 {ACCENT});
    border-radius:4px; }}
QTabWidget::pane {{ border:none; background:{PANEL}; }}
QTabBar::tab {{
    background:{BG}; color:{SUBTEXT}; padding:8px 18px; border:none;
    border-bottom:2px solid transparent; }}
QTabBar::tab:selected {{ color:{ACCENT}; border-bottom:2px solid {ACCENT}; background:{PANEL}; }}
QTabBar::tab:hover    {{ color:{TEXT};   background:{CARD}; }}
QStatusBar {{ background:{PANEL}; color:{SUBTEXT}; border-top:1px solid {BORDER}; font-size:9pt; }}
QStatusBar::item {{ border:none; }}
QToolTip {{ background:{CARD}; color:{TEXT}; border:1px solid {ACCENT2}; padding:4px; }}
"""

# ── Stat card ────────────────────────────────────────────────────────────────
class StatCard(QFrame):
    def __init__(self, icon, title, unit=""):
        super().__init__(); self.setObjectName("card")
        vl = QVBoxLayout(self); vl.setSpacing(2); vl.setContentsMargins(10,8,10,8)
        row = QHBoxLayout()
        ic  = QLabel(icon);  ic.setStyleSheet(f"color:{ACCENT}; font-size:13pt; background:transparent;")
        ttl = QLabel(title); ttl.setStyleSheet(f"color:{SUBTEXT}; font-size:8pt; background:transparent; letter-spacing:1px;")
        row.addWidget(ic); row.addWidget(ttl); row.addStretch()
        vl.addLayout(row)
        self.val = QLabel("—")
        self.val.setStyleSheet(f"color:{TEXT}; font-size:11pt; font-weight:bold; background:transparent;")
        ul = QLabel(unit); ul.setStyleSheet(f"color:{SUBTEXT}; font-size:8pt; background:transparent;")
        vl.addWidget(self.val); vl.addWidget(ul)

    def set(self, txt, color=TEXT):
        self.val.setText(txt)
        self.val.setStyleSheet(f"color:{color}; font-size:11pt; font-weight:bold; background:transparent;")

# ── Ground-Station card widget ───────────────────────────────────────────────
class GSCard(QFrame):
    """One collapsible ground-station entry with Name / Lat / Lon / Alt."""
    removed = pyqtSignal(object)   # emits self

    def __init__(self, index: int, parent=None):
        super().__init__(parent)
        self.index = index
        color = GS_COLORS[index % len(GS_COLORS)]
        self.setObjectName("gs_card")
        self.setStyleSheet(f"#gs_card {{ border-left: 3px solid {color}; }}")

        root = QVBoxLayout(self); root.setSpacing(6); root.setContentsMargins(10,8,10,10)

        # Header row
        hdr = QHBoxLayout(); hdr.setSpacing(6)
        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color:{color}; font-size:10pt; background:transparent;")
        self.title_lbl = QLabel(f"GS {index+1}")
        self.title_lbl.setStyleSheet(f"color:{color}; font-weight:bold; font-size:9pt; background:transparent;")
        self.name_edit = QLineEdit(f"Station {index+1}")
        self.name_edit.setPlaceholderText("Station name")
        self.name_edit.setFixedHeight(26)
        self.name_edit.textChanged.connect(lambda t: self.title_lbl.setText(t or f"GS {index+1}"))
        del_btn = QPushButton("✕"); del_btn.setObjectName("del")
        del_btn.setFixedSize(28, 26)
        del_btn.setToolTip("Remove this ground station")
        del_btn.clicked.connect(lambda: self.removed.emit(self))
        hdr.addWidget(self.dot)
        hdr.addWidget(self.title_lbl)
        hdr.addWidget(self.name_edit, stretch=1)
        hdr.addWidget(del_btn)
        root.addLayout(hdr)

        # Fields
        form = QFormLayout(); form.setSpacing(6); form.setContentsMargins(0,4,0,0)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lat = QLineEdit("0.000000"); self.lat.setPlaceholderText("e.g. 13.0827")
        self.lon = QLineEdit("0.000000"); self.lon.setPlaceholderText("e.g. 80.2707")
        self.alt = QLineEdit("0.0");      self.alt.setPlaceholderText("e.g. 16.0")
        for field, lbl_txt in [(self.lat,"Latitude (°)"),(self.lon,"Longitude (°)"),(self.alt,"Altitude (m)")]:
            field.setMinimumHeight(28)
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet(f"color:{SUBTEXT}; font-size:8pt; background:transparent;")
            form.addRow(lbl, field)
        root.addLayout(form)

    def get_gs(self):
        """Return (name, lat, lon, alt) or raise ValueError."""
        la = float(self.lat.text()); lo = float(self.lon.text()); al = float(self.alt.text())
        if not (-90 <= la <= 90 and -180 <= lo <= 180):
            raise ValueError(f"{self.name_edit.text()}: Lat must be ±90, Lon ±180")
        return self.name_edit.text().strip() or f"GS{self.index+1}", la, lo, al


# ── Main App ─────────────────────────────────────────────────────────────────
class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("  LLA → AES  |  Multi Ground Station Tracker")
        self.resize(1440, 860); self.setMinimumSize(1100, 680)
        self.setStyleSheet(SS)
        self.df = self.res = None
        self.point_summary = []
        self.gs_cards: list[GSCard] = []
        self.sig = Sig()
        self.sig.done.connect(self._on_done)
        self.sig.err.connect(lambda m: (QMessageBox.critical(self, "Error", m), self._reset_btn()))
        self.sig.prog.connect(self.pb.setValue if hasattr(self, 'pb') else lambda v: None)
        self._build()
        
        # ── Requested Default Ranges & Telemetry Stations ───────────────────
        default_stations = [
            ("ITR Chandipur [LC3]", 21.437, 87.016, 10.0),
            ("Dhamara Radar Stn", 20.831, 86.914, 12.0),
            ("Abdul Kalam Island [LC4]", 20.754, 87.084, 5.0),
            ("ITR Junput [WB]", 21.721, 87.794, 8.0),
            ("Paradip Telemetry", 20.274, 86.668, 6.0),
            ("DRDO ATR Chitradurga", 14.231, 76.435, 730.0),
            ("Nagayalanka Range", 15.945, 80.912, 4.0),
            ("SDSC Sriharikota", 13.720, 80.230, 7.0),
            ("Port Blair St", 11.638, 92.714, 15.0)
        ]
        for name, lat, lon, alt in default_stations:
            self._add_gs(name, lat, lon, alt)

    # ── Build ────────────────────────────────────────────────────────────────
    def _build(self):
        root = QWidget(); self.setCentralWidget(root)
        hl = QHBoxLayout(root); hl.setSpacing(0); hl.setContentsMargins(0,0,0,0)
        side = self._sidebar(); side.setFixedWidth(380)
        hl.addWidget(side)
        hl.addWidget(self._main_area(), stretch=1)
        self.sb = QStatusBar(); self.setStatusBar(self.sb)
        self.sig.prog.connect(self.pb.setValue)
        self._set_status("Load a CSV / Excel trajectory file to begin.", SUBTEXT)

    def _sidebar(self):
        scroll = QScrollArea()
        scroll.setObjectName("sidebar")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(
            f"QScrollArea{{background:{PANEL};border:none;}}"
            f"QScrollBar:vertical{{background:{PANEL};width:5px;border:none;}}"
            f"QScrollBar::handle:vertical{{background:{BORDER};border-radius:2px;}}"
        )
        w = QWidget(); w.setObjectName("sidebar")
        self._side_vl = QVBoxLayout(w)
        self._side_vl.setSpacing(12); self._side_vl.setContentsMargins(14,14,14,14)
        vl = self._side_vl

        # Logo
        logo = QLabel("⬡  GS TRACKER")
        logo.setStyleSheet(f"color:{ACCENT}; font-size:13pt; font-weight:900; letter-spacing:3px; background:transparent;")
        sub = QLabel("LLA → Azimuth · Elevation · Slant Range  |  Multi-Station")
        sub.setStyleSheet(f"color:{SUBTEXT}; font-size:8pt; background:transparent;")
        vl.addWidget(logo); vl.addWidget(sub); vl.addWidget(self._divider())

        # Data source
        vl.addWidget(self._sec("📁  DATA SOURCE"))
        fc = QFrame(); fc.setObjectName("card"); fl = QGridLayout(fc); fl.setSpacing(6)
        self.fpath = QLineEdit(readOnly=True, placeholderText="No file selected…")
        b_browse = QPushButton("Browse"); b_browse.clicked.connect(self._browse)
        b_load   = QPushButton("Load File"); b_load.clicked.connect(self._load)
        fl.addWidget(self.fpath, 0, 0, 1, 2)
        fl.addWidget(b_browse, 1, 0); fl.addWidget(b_load, 1, 1)
        vl.addWidget(fc)

        # Column mapping
        vl.addWidget(self._sec("🗂  COLUMN MAPPING"))
        cc = QFrame(); cc.setObjectName("card")
        cl = QVBoxLayout(cc); cl.setSpacing(8); cl.setContentsMargins(8,8,8,8)
        self.c_time = QComboBox(); self.c_lat = QComboBox()
        self.c_lon  = QComboBox(); self.c_alt = QComboBox()
        for lbl_txt, cb, clr in [("Time / Epoch", self.c_time, GOLD),
                                   ("Latitude (°)",  self.c_lat,  ACCENT),
                                   ("Longitude (°)", self.c_lon,  ACCENT),
                                   ("Altitude (m)",  self.c_alt,  ACCENT)]:
            lb = QLabel(lbl_txt)
            lb.setStyleSheet(f"color:{clr}; background:transparent; font-size:8pt; font-weight:bold; letter-spacing:1px;")
            cb.setEnabled(False); cb.setMinimumHeight(30)
            cb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            cl.addWidget(lb); cl.addWidget(cb)
        vl.addWidget(cc)

        # Ground stations header
        gs_hdr = QHBoxLayout()
        gs_sec = self._sec("📡  GROUND STATIONS")
        self.gs_count_lbl = QLabel("(1)")
        self.gs_count_lbl.setStyleSheet(f"color:{SUBTEXT}; font-size:8pt; background:transparent;")
        gs_hdr.addWidget(gs_sec); gs_hdr.addWidget(self.gs_count_lbl); gs_hdr.addStretch()
        vl.addLayout(gs_hdr)

        # Container for GS cards
        self._gs_container = QWidget()
        self._gs_vl = QVBoxLayout(self._gs_container)
        self._gs_vl.setSpacing(8); self._gs_vl.setContentsMargins(0,0,0,0)
        vl.addWidget(self._gs_container)

        # Add GS button
        self.add_gs_btn = QPushButton("＋  Add Ground Station")
        self.add_gs_btn.setObjectName("add")
        self.add_gs_btn.clicked.connect(self._add_gs)
        vl.addWidget(self.add_gs_btn)

        # Time filter
        vl.addWidget(self._sec("🕐  TIME FILTER  (optional)"))
        tc = QFrame(); tc.setObjectName("card")
        tl = QFormLayout(tc); tl.setSpacing(8); tl.setContentsMargins(10,10,10,10)
        tl.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.t_from = QLineEdit(placeholderText="e.g. 2024-01-01 00:00:00")
        self.t_to   = QLineEdit(placeholderText="e.g. 2024-01-01 23:59:59")
        self.t_from.setMinimumHeight(30); self.t_to.setMinimumHeight(30)
        lb1 = QLabel("From"); lb1.setStyleSheet(f"color:{SUBTEXT}; background:transparent; font-size:9pt;")
        lb2 = QLabel("To");   lb2.setStyleSheet(f"color:{SUBTEXT}; background:transparent; font-size:9pt;")
        tl.addRow(lb1, self.t_from); tl.addRow(lb2, self.t_to)
        vl.addWidget(tc)

        # Actions
        vl.addWidget(self._divider())
        self.btn_cv = QPushButton("▶   CONVERT  ALL STATIONS")
        self.btn_cv.setObjectName("convert"); self.btn_cv.setEnabled(False)
        self.btn_cv.clicked.connect(self._convert)
        vl.addWidget(self.btn_cv)
        row = QHBoxLayout(); row.setSpacing(8)
        self.btn_csv = QPushButton("⬇ CSV");   self.btn_csv.setObjectName("exp"); self.btn_csv.setEnabled(False)
        self.btn_xl  = QPushButton("⬇ Excel"); self.btn_xl.setObjectName("exp");  self.btn_xl.setEnabled(False)
        self.btn_csv.clicked.connect(lambda: self._export("csv"))
        self.btn_xl.clicked.connect(lambda: self._export("xlsx"))
        row.addWidget(self.btn_csv); row.addWidget(self.btn_xl)
        vl.addLayout(row)
        clr_btn = QPushButton("✕  Clear All"); clr_btn.setObjectName("sec")
        clr_btn.clicked.connect(self._clear)
        vl.addWidget(clr_btn); vl.addStretch()

        scroll.setWidget(w)
        return scroll

    def _main_area(self):
        w = QWidget(); vl = QVBoxLayout(w); vl.setSpacing(0); vl.setContentsMargins(0,0,0,0)

        # Stats bar
        stats_bar = QWidget()
        stats_bar.setStyleSheet(f"background:{PANEL}; border-bottom:1px solid {BORDER};")
        sb_l = QHBoxLayout(stats_bar); sb_l.setContentsMargins(16,10,16,10); sb_l.setSpacing(10)
        self.sc_pts  = StatCard("◎", "TOTAL POINTS")
        self.sc_gs   = StatCard("📡", "STATIONS")
        self.sc_az   = StatCard("🧭", "AZIMUTH RANGE", "°")
        self.sc_el   = StatCard("↗",  "ELEVATION RANGE", "°")
        self.sc_sr   = StatCard("📏", "SLANT RANGE", "km")
        self.sc_vis  = StatCard("👁", "ACQUIRED", "> 5° El")
        for sc in (self.sc_pts, self.sc_gs, self.sc_az, self.sc_el, self.sc_sr, self.sc_vis):
            sb_l.addWidget(sc, stretch=1)
        vl.addWidget(stats_bar)

        # Tabs
        self.tabs = QTabWidget(); self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._result_tab(), "  ALL RESULTS  ")
        self.tabs.addTab(self._raw_tab(),    "  RAW DATA  ")
        self.tabs.addTab(self._map_tab(),    "  TRAJECTORY MAP  ")
        vl.addWidget(self.tabs, stretch=1)

        # Progress bar
        self.pb = QProgressBar(maximum=100, visible=False, textVisible=False)
        self.pb.setFixedHeight(5); vl.addWidget(self.pb)
        return w

    def _result_tab(self):
        f = QWidget(); vl = QVBoxLayout(f); vl.setContentsMargins(0,0,0,0); vl.setSpacing(0)
        fb = QWidget(); fb.setStyleSheet(f"background:{CARD}; border-bottom:1px solid {BORDER};")
        fl = QHBoxLayout(fb); fl.setContentsMargins(12,8,12,8); fl.setSpacing(8)
        lbl_f = QLabel("  🔍  Min Elevation (°):")
        lbl_f.setStyleSheet(f"color:{SUBTEXT}; background:transparent;")
        self.filter_el = QLineEdit(placeholderText="e.g. 5")
        self.filter_el.setFixedWidth(100); self.filter_el.returnPressed.connect(self._apply_filter)
        lbl_gs = QLabel("  Station:")
        lbl_gs.setStyleSheet(f"color:{SUBTEXT}; background:transparent;")
        self.filter_gs = QComboBox(); self.filter_gs.addItem("All Stations")
        self.filter_gs.setFixedWidth(160); self.filter_gs.currentIndexChanged.connect(self._apply_filter)
        btn_f   = QPushButton("Apply");   btn_f.setFixedWidth(70);   btn_f.clicked.connect(self._apply_filter)
        btn_rst = QPushButton("Reset");   btn_rst.setObjectName("sec"); btn_rst.setFixedWidth(70)
        btn_rst.clicked.connect(self._reset_filter)
        fl.addWidget(lbl_f); fl.addWidget(self.filter_el)
        fl.addWidget(lbl_gs); fl.addWidget(self.filter_gs)
        fl.addWidget(btn_f); fl.addWidget(btn_rst); fl.addStretch()
        self.row_count_lbl = QLabel("")
        self.row_count_lbl.setStyleSheet(f"color:{SUBTEXT}; font-size:9pt; background:transparent;")
        fl.addWidget(self.row_count_lbl)
        vl.addWidget(fb)
        
        self.res_table = self._make_table(
            ["Station","Time","Lat °","Lon °","Alt m","Azimuth °","Elevation °","Slant Range km","Status"])
        vl.addWidget(self.res_table)
        return f

    def _raw_tab(self):
        f = QWidget(); vl = QVBoxLayout(f); vl.setContentsMargins(0,0,0,0)
        self.raw_table = self._make_table([]); vl.addWidget(self.raw_table)
        return f

    def _map_tab(self):
        f = QWidget(); vl = QVBoxLayout(f); vl.setContentsMargins(0,0,0,0)
        if WEBENGINE_AVAILABLE:
            self.map_view = QWebEngineView()
            self.map_view.setHtml(self._map_html([], []))
            vl.addWidget(self.map_view)
        else:
            lbl = QLabel(
                "Trajectory Map requires PyQtWebEngine.\n\n"
                "Install it with:   pip install PyQtWebEngine\n"
                "then restart the application."
            )
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(f"color:{SUBTEXT}; font-size:11pt; background:transparent;")
            vl.addWidget(lbl)
        return f

    def _map_html(self, traj_points, stations):
        html = MAP_HTML_TEMPLATE
        html = html.replace("__TRAJ_POINTS__", json.dumps(traj_points))
        html = html.replace("__STATIONS__", json.dumps(stations))
        return html

    def _update_map(self):
        if not WEBENGINE_AVAILABLE or not hasattr(self, "map_view"):
            return

        total = len(self.point_summary)
        traj_points = []

        if total > 0:
            step = max(1, total // 40)
            for i, p in enumerate(self.point_summary):
                frac = p["frac"]
                if frac >= 0.5:
                    color = GREEN
                elif frac > 0:
                    color = YELLOW
                else:
                    color = RED
                show_marker = (i == 0 or i == total - 1 or i % step == 0)
                traj_points.append({
                    "lat": p["lat"], "lon": p["lon"],
                    "color": color, "marker": show_marker
                })

        stations = []
        for idx, card in enumerate(self.gs_cards):
            try:
                name, la, lo, al = card.get_gs()
            except ValueError:
                continue
            stations.append({
                "name": name, "lat": la, "lon": lo,
                "color": GS_COLORS[idx % len(GS_COLORS)]
            })

        self.map_view.setHtml(self._map_html(traj_points, stations))

    def _make_table(self, headers):
        t = QTableWidget()
        t.setAlternatingRowColors(True)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.horizontalHeader().setHighlightSections(False)
        t.setShowGrid(True); t.setFrameShape(QFrame.NoFrame)
        if headers:
            t.setColumnCount(len(headers)); t.setHorizontalHeaderLabels(headers)
        return t

    # ── GS management ────────────────────────────────────────────────────────
    def _add_gs(self, name=None, lat_val=None, lon_val=None, alt_val=None):
        if isinstance(name, bool):
            name = None
            
        idx  = len(self.gs_cards)
        card = GSCard(idx, self)
        
        if name is not None:
            card.name_edit.setText(str(name))
        if lat_val is not None:
            card.lat.setText(str(lat_val))
        if lon_val is not None:
            card.lon.setText(str(lon_val))
        if alt_val is not None:
            card.alt.setText(str(alt_val))
            
        card.removed.connect(self._remove_gs)
        self._gs_vl.addWidget(card)
        self.gs_cards.append(card)
        self._refresh_gs_ui()

    def _remove_gs(self, card: GSCard):
        if len(self.gs_cards) == 1:
            QMessageBox.information(self, "Keep 1", "At least one ground station is required."); return
        self.gs_cards.remove(card)
        self._gs_vl.removeWidget(card); card.setParent(None); card.deleteLater()
        for i, c in enumerate(self.gs_cards):
            c.index = i
            c.title_lbl.setText(c.name_edit.text() or f"GS {i+1}")
        self._refresh_gs_ui()

    def _refresh_gs_ui(self):
        n = len(self.gs_cards)
        self.gs_count_lbl.setText(f"({n})")
        self.add_gs_btn.setEnabled(n < 20)
        prev = self.filter_gs.currentText()
        self.filter_gs.blockSignals(True)
        self.filter_gs.clear(); self.filter_gs.addItem("All Stations")
        for c in self.gs_cards:
            self.filter_gs.addItem(c.name_edit.text() or f"GS {c.index+1}")
        idx = self.filter_gs.findText(prev)
        self.filter_gs.setCurrentIndex(max(0, idx))
        self.filter_gs.blockSignals(False)

    # ── File ─────────────────────────────────────────────────────────────────
    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open Trajectory", "",
                                           "Data files (*.csv *.xlsx *.xls)")
        if p: self.fpath.setText(p)

    def _load(self):
        p = self.fpath.text().strip()
        if not p: return
        try:
            self.df = pd.read_csv(p) if p.lower().endswith(".csv") else pd.read_excel(p)
            self._fill_raw(self.df)
            cols  = self.df.columns.tolist()
            lower = [c.lower() for c in cols]
            for cb in (self.c_time, self.c_lat, self.c_lon, self.c_alt):
                cb.clear(); cb.addItem("— none —"); cb.addItems(cols); cb.setEnabled(True)
            for cb, kws in [(self.c_time, ["time","epoch","utc","timestamp","date"]),
                            (self.c_lat,  ["lat","latitude"]),
                            (self.c_lon,  ["lon","long","longitude"]),
                            (self.c_alt,  ["alt","altitude","height","elev"])]:
                for i, c in enumerate(lower):
                    if any(k in c for k in kws): cb.setCurrentIndex(i+1); break
            self.btn_cv.setEnabled(True)
            self._set_status(f"Loaded  {len(self.df):,} rows × {len(cols)} columns  ←  {p}", ACCENT)
        except Exception as e:
            QMessageBox.critical(self, "Load Error", str(e))

    def _fill_raw(self, df):
        t = self.raw_table; t.clearContents()
        cols = df.columns.tolist(); show = df.head(500)
        t.setColumnCount(len(cols)); t.setRowCount(len(show))
        t.setHorizontalHeaderLabels(cols)
        for r, row in enumerate(show.itertuples(index=False)):
            for c, v in enumerate(row):
                item = QTableWidgetItem(str(v)); item.setTextAlignment(Qt.AlignCenter)
                t.setItem(r, c, item)

    # ── Convert ───────────────────────────────────────────────────────────────
    def _collect_gs(self):
        stations = []
        for card in self.gs_cards:
            try:
                stations.append(card.get_gs())
            except ValueError as e:
                QMessageBox.warning(self, "GS Input Error", str(e)); return None
        return stations

    def _convert(self):
        if self.df is None: return
        stations = self._collect_gs()
        if not stations: return
        cl = self.c_lat.currentText(); co = self.c_lon.currentText()
        ca = self.c_alt.currentText(); ct = self.c_time.currentText()
        if "—" in (cl, co, ca):
            QMessageBox.warning(self, "Columns", "Select Latitude, Longitude and Altitude columns."); return

        work_df = self.df.copy()
        t_from  = self.t_from.text().strip(); t_to = self.t_to.text().strip()
        if ct != "— none —" and (t_from or t_to):
            try:
                work_df[ct] = pd.to_datetime(work_df[ct], infer_datetime_format=True)
                if t_from: work_df = work_df[work_df[ct] >= pd.to_datetime(t_from)]
                if t_to:   work_df = work_df[work_df[ct] <= pd.to_datetime(t_to)]
                if work_df.empty:
                    QMessageBox.warning(self, "Time Filter", "No rows in the selected range."); return
            except Exception as e:
                QMessageBox.warning(self, "Time Filter Error", str(e)); return

        self.btn_cv.setEnabled(False); self.pb.setVisible(True); self.pb.setValue(0)
        self._set_status(f"Converting {len(work_df):,} points × {len(stations)} stations…", GOLD)
        total_ops = len(work_df) * len(stations)

        def work():
            try:
                out = []; done = 0
                n_points = len(work_df)
                acquired_counts = [0] * n_points
                point_lat = [None] * n_points
                point_lon = [None] * n_points
                for gs_name, gs_la, gs_lo, gs_al in stations:
                    gs = (gs_la, gs_lo, gs_al)
                    for i, (_, row) in enumerate(work_df.iterrows()):
                        az, el, sr = aes(gs, (float(row[cl]), float(row[co]), float(row[ca])))
                        t_val = str(row[ct]) if ct != "— none —" else str(i)
                        status = "ACQUIRED" if el >= 5 else "BELOW HORIZON"
                        out.append({
                            "Station":        gs_name,
                            "Time":           t_val,
                            "Lat(°)":         round(float(row[cl]), 6),
                            "Lon(°)":         round(float(row[co]), 6),
                            "Alt(m)":         round(float(row[ca]), 2),
                            "Azimuth(°)":     round(az, 4),
                            "Elevation(°)":   round(el, 4),
                            "SlantRange(km)": round(sr, 4),
                            "Status":         status,
                        })
                        if status == "ACQUIRED":
                            acquired_counts[i] += 1
                        point_lat[i] = float(row[cl])
                        point_lon[i] = float(row[co])
                        done += 1
                        self.sig.prog.emit(int(done / total_ops * 100))
                n_stations = len(stations)
                point_summary = [
                    {
                        "lat": point_lat[i],
                        "lon": point_lon[i],
                        "frac": (acquired_counts[i] / n_stations) if n_stations else 0
                    }
                    for i in range(n_points)
                ]
                self.sig.done.emit((pd.DataFrame(out), point_summary))
            except Exception as e:
                self.sig.err.emit(str(e))

        threading.Thread(target=work, daemon=True).start()

    def _on_done(self, payload):
        df, point_summary = payload
        self.res = df
        self.point_summary = point_summary
        self._refresh_gs_ui()
        self._fill_result(df)
        self._update_stats(df)
        self._update_map()
        self.pb.setVisible(False); self._reset_btn()
        self.btn_csv.setEnabled(True); self.btn_xl.setEnabled(True)
        acq = len(df[df["Status"] == "ACQUIRED"])
        self._set_status(
            f"✔  {len(df):,} rows  |  {df['Station'].nunique()} stations  |  {acq:,} acquired", GREEN)

    # ── Table fill ────────────────────────────────────────────────────────────
    def _fill_result(self, df):
        t = self.res_table; t.clearContents()
        int_cols = ["Station","Time","Lat(°)","Lon(°)","Alt(m)",
                    "Azimuth(°)","Elevation(°)","SlantRange(km)","Status"]
        t.setColumnCount(len(int_cols)); t.setRowCount(len(df))
        t.setHorizontalHeaderLabels(
            ["Station","Time","Lat °","Lon °","Alt m","Azimuth °","Elevation °","Slant Range km","Status"])

        stations = list(df["Station"].unique())
        st_color = {s: GS_COLORS[i % len(GS_COLORS)] for i, s in enumerate(stations)}

        for r, (_, row) in enumerate(df.iterrows()):
            el     = float(row["Elevation(°)"])
            status = row["Status"]
            st     = row["Station"]
            row_bg = QColor(0,255,159,15) if el>=30 else QColor(255,201,71,12) if el>=5 else None
            for c, key in enumerate(int_cols):
                item = QTableWidgetItem(str(row[key]))
                item.setTextAlignment(Qt.AlignCenter)
                if c == 0:
                    item.setForeground(QColor(st_color[st]))
                    item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                if c == 6:
                    clr = GREEN if el>=30 else YELLOW if el>=5 else RED
                    item.setForeground(QColor(clr)); item.setFont(QFont("Segoe UI",9,QFont.Bold))
                if c == 8:
                    item.setForeground(QColor(GREEN if status=="ACQUIRED" else RED))
                    item.setFont(QFont("Segoe UI",8,QFont.Bold))
                if row_bg: item.setBackground(row_bg)
                t.setItem(r, c, item)
        self.row_count_lbl.setText(f"{len(df):,} rows")
        t.scrollToTop()

    def _update_stats(self, df):
        acq = df[df["Status"] == "ACQUIRED"]
        self.sc_pts.set(f"{len(df):,}", ACCENT)
        self.sc_gs.set(f"{df['Station'].nunique()}", ACCENT)
        self.sc_az.set(f"{df['Azimuth(°)'].min():.1f}° – {df['Azimuth(°)'].max():.1f}°")
        el_min = df['Elevation(°)'].min(); el_max = df['Elevation(°)'].max()
        self.sc_el.set(f"{el_min:.1f}° – {el_max:.1f}°",
                       GREEN if el_max>=30 else YELLOW if el_max>=5 else RED)
        self.sc_sr.set(f"{df['SlantRange(km)'].min():.1f} – {df['SlantRange(km)'].max():.1f}")
        vis_pct = len(acq)/len(df)*100 if len(df) else 0
        self.sc_vis.set(f"{len(acq):,}  ({vis_pct:.0f}%)", GREEN if vis_pct>50 else YELLOW)

    # ── Filter ────────────────────────────────────────────────────────────────
    def _apply_filter(self):
        if self.res is None: return
        df = self.res.copy()
        sel = self.filter_gs.currentText()
        if sel != "All Stations":
            df = df[df["Station"] == sel]
        txt = self.filter_el.text().strip()
        if txt:
            try:
                df = df[df["Elevation(°)"] >= float(txt)]
            except ValueError:
                QMessageBox.warning(self, "Filter", "Enter a numeric elevation threshold."); return
        self._fill_result(df)
        self._set_status(f"Filter applied → {len(df):,} rows", GOLD)

    def _reset_filter(self):
        self.filter_el.clear(); self.filter_gs.setCurrentIndex(0)
        if self.res is not None: self._fill_result(self.res)

    # ── Export ────────────────────────────────────────────────────────────────
    def _export(self, fmt):
        if self.res is None: return
        ext = "CSV (*.csv)" if fmt == "csv" else "Excel (*.xlsx)"
        p, _ = QFileDialog.getSaveFileName(self, "Save", f"aes_multi_output.{fmt}", ext)
        if p:
            if fmt == "csv":
                self.res.to_csv(p, index=False)
            else:
                with pd.ExcelWriter(p, engine="openpyxl") as writer:
                    self.res.to_excel(writer, sheet_name="All Stations", index=False)
                    for st in self.res["Station"].unique():
                        sheet = st[:31]
                        self.res[self.res["Station"]==st].to_excel(writer, sheet_name=sheet, index=False)
            self._set_status(f"Saved → {p}", GREEN)

    # ── Clear ─────────────────────────────────────────────────────────────────
    def _clear(self):
        self.df = self.res = None; self.point_summary = []; self.fpath.clear()
        self.res_table.clearContents(); self.res_table.setRowCount(0)
        self.raw_table.clearContents(); self.raw_table.setRowCount(0)
        for cb in (self.c_time, self.c_lat, self.c_lon, self.c_alt):
            cb.clear(); cb.setEnabled(False)
        self.btn_cv.setEnabled(False); self.btn_csv.setEnabled(False); self.btn_xl.setEnabled(False)
        for sc in (self.sc_pts, self.sc_gs, self.sc_az, self.sc_el, self.sc_sr, self.sc_vis):
            sc.set("—")
        self.row_count_lbl.setText("")
        if WEBENGINE_AVAILABLE and hasattr(self, "map_view"):
            self.map_view.setHtml(self._map_html([], []))
        self._set_status("Cleared.", SUBTEXT)

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _reset_btn(self): self.btn_cv.setEnabled(True)

    def _sec(self, txt):
        l = QLabel(txt); l.setObjectName("sec_title")
        l.setStyleSheet(f"color:{ACCENT}; font-size:8pt; font-weight:bold; letter-spacing:2px;"
                        f"background:transparent; border-bottom:1px solid {BORDER}; padding-bottom:4px;")
        return l

    def _divider(self):
        d = QFrame(); d.setFrameShape(QFrame.HLine)
        d.setStyleSheet(f"color:{BORDER}; background:{BORDER}; max-height:1px;")
        return d

    def _set_status(self, msg, color=None):
        clr = color or SUBTEXT; self.sb.showMessage(f"  {msg}")
        self.sb.setStyleSheet(
            f"QStatusBar{{background:{PANEL};color:{clr};"
            f"border-top:1px solid {BORDER};font-size:9pt;}}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = App(); w.show()
    sys.exit(app.exec_())