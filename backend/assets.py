"""Only these files can be served by the local map or shipped in a Pages build."""

from pathlib import Path

WEB = Path(__file__).with_name("web")
PUBLIC_FILES = (
    "index.html", "style.css", "app.js", "icons.svg", "logo.svg", "campus-scene.svg",
    "edueat.mp4", "schools.json", "areas.json", "campuses.js", "directory.js",
    "fonts/inter-LICENSE", "fonts/inter.woff2", "fonts/manrope-LICENSE", "fonts/manrope.woff2",
    "vendor/lucide-LICENSE", "vendor/leaflet/LICENSE",
    "vendor/leaflet/leaflet.css", "vendor/leaflet/leaflet.js",
    "vendor/leaflet/images/layers-2x.png", "vendor/leaflet/images/layers.png",
    "vendor/leaflet/images/marker-icon-2x.png", "vendor/leaflet/images/marker-icon.png",
    "vendor/leaflet/images/marker-shadow.png",
    "vendor/maplibre/LICENSE", "vendor/maplibre/leaflet-maplibre-gl.js",
    "vendor/maplibre/maplibre-gl-leaflet-LICENSE",
    "vendor/maplibre/maplibre-gl.css", "vendor/maplibre/maplibre-gl.js",
)
