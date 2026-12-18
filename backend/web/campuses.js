'use strict';

// Campus color is tied to the city selector, never to the current event results.
const campusColors = ['#2552b8', '#bb2d49', '#7850ac', '#007979', '#ad581a', '#086c9e', '#8c4076', '#4654a2', '#527129', '#8b4b43', '#116585'];
const campusColor = (area, label) => campusColors[area.schools.indexOf(label) % campusColors.length];

class CampusLayer {
  constructor(map, onSelect) {
    this.map = map;
    this.onSelect = onSelect;
    this.shapes = L.layerGroup().addTo(map);
    this.labels = L.layerGroup().addTo(map);
    this.campuses = [];
    this.areas = {};
    map.createPane('campus-labels').style.zIndex = 620;
    const anchors = map.createPane('campus-anchors');
    anchors.style.zIndex = 610;
    anchors.style.pointerEvents = 'none';
    map.on('moveend resize', () => this.positionLabels());
  }

  display(area, selection, directory) {
    const active = area.schools.filter((name) => selection === 'all' || selection === 'City' || selection === name);
    const key = JSON.stringify([area.id, selection]);
    if (key === this.key) return;
    this.key = key;
    this.shapes.clearLayers();
    this.labels.clearLayers();
    this.campuses = [];
    this.bounds = L.latLngBounds([]);
    for (const name of active) {
      const id = area.campuses[name];
      const school = directory.byId.get(id);
      if (!school) continue;
      const color = campusColor(area, name);
      const selected = selection === name;
      const geometry = this.areas[id];
      const title = school.name;
      const select = () => this.onSelect(name);
      const center = L.latLng(school.center);
      this.bounds.extend(center);
      let footprint;
      if (geometry?.length) {
        const group = L.geoJSON({ type: 'MultiPolygon', coordinates: geometry }, {
          style: {
            color, weight: selected ? 2.6 : 2, opacity: 0.92,
            fillColor: color, fillOpacity: selected ? 0.24 : 0.18,
            className: 'campus-area', bubblingMouseEvents: false,
          },
          onEachFeature: (_, layer) => {
            layer.on('click', select);
          },
        }).addTo(this.shapes);
        group.eachLayer((layer) => layer.getElement()?.setAttribute('data-school', name));
        footprint = group.getBounds();
        this.bounds.extend(footprint);
      } else {
        // No reliable outline. Show a point at the NCES location, never a guessed boundary.
        const dot = L.circleMarker(center, {
          className: 'campus-point', color: '#fff', weight: 3, radius: 8, fillColor: color, fillOpacity: 1,
        }).on('click', select).addTo(this.shapes);
        dot.getElement()?.setAttribute('data-school', name);
      }
      this.campuses.push({ name, title, center, color, footprint, select });
    }
    this.positionLabels();
  }

  setAreas(areas) {
    this.areas = areas;
    this.key = null;
  }

  // At a city-wide scale a whole campus can be smaller than an event pin.
  // Keep its exact location legible even if there is no room for its name.
  overview() {
    return this.campuses.length > 2 && this.map.getZoom() < 13;
  }

  positionLabels() {
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(() => {
      this.labels.clearLayers();
      const size = this.map.getSize();
      if (!size.x || !size.y) return;
      const canvas = this.map.getContainer().getBoundingClientRect();
      const occupied = [];
      for (const el of document.querySelectorAll('#campus, #tools, #key, #toggle, #map .event-pin, #moreCampuses')) {
        const r = el.getBoundingClientRect();
        if (!r.width) continue;
        occupied.push([r.left - canvas.left, r.top - canvas.top, r.right - canvas.left, r.bottom - canvas.top]);
      }
      const overview = this.overview();
      if (overview) {
        for (const { center, color } of this.campuses) {
          const { x, y } = this.map.latLngToContainerPoint(center);
          occupied.push([x - 6, y - 6, x + 6, y + 6]);
          L.circleMarker(center, {
            pane: 'campus-anchors', weight: 2, radius: 5, color: '#fff', fillColor: color,
            fillOpacity: 1, interactive: false, className: 'campus-anchor',
          }).addTo(this.labels);
        }
      }
      for (const { name, title, center, color, footprint, select } of this.campuses) {
        const point = this.map.latLngToContainerPoint(center);
        if (point.x < 0 || point.y < 0 || point.x > size.x || point.y > size.y) continue;
        const width = Math.min(173, Math.ceil(name.length * (size.x < 620 ? 6.9 : 7.6)) + 40);
        const top = footprint ? this.map.latLngToContainerPoint(footprint.getNorthWest()).y : point.y;
        const offsets = overview ? [-27, 27, -43, 43, -59, 59, 0] : [Math.max(top - point.y - 15, -94), -33, 32, -65, 66];
        const sides = overview ? [0, -22, 22, -45, 45, -67, 67] : [0, -38, 38, -72, 72];
        let found;
        let best = Infinity;
        for (const dy of offsets) {
          for (const dx of sides) {
            const x = point.x + dx, y = point.y + dy;
            // Prefer a close label to a long leader that crosses a neighborhood.
            const cost = overview ? Math.hypot(dx, dy) : 0;
            if (cost >= best || cost > 76) continue;
            if (x < width / 2 + 6 || x > size.x - width / 2 - 6 || y < 20 || y > size.y - 36) continue;
            if (occupied.some(([l, t, r, b]) =>
              x + width / 2 + 3 > l && x - width / 2 - 3 < r && y + 17 > t && y - 17 < b)) continue;
            best = cost;
            found = [x, y];
          }
        }
        if (!found) continue;
        const [x, y] = found;
        occupied.push([x - width / 2, y - 14, x + width / 2, y + 14]);
        const label = this.map.containerPointToLatLng(found);
        if (this.campuses.length > 2 || x !== point.x) {
          L.polyline([center, label], {
            weight: 1.8, opacity: 0.9, color, interactive: false, dashArray: '3 3',
          }).addTo(this.labels);
          if (!overview) L.circleMarker(center, {
            weight: 1.5, radius: 4, color: '#fff', fillColor: color, fillOpacity: 1, interactive: false,
          }).addTo(this.labels);
        }
        const marker = L.marker(label, {
          pane: 'campus-labels', title, alt: title,
          icon: L.divIcon({
            className: 'school-marker', iconSize: [width, 28],
            html: '<span class="school-label" style="--school:' + color + '">' +
              icon('graduation-cap') + '<b>' + esc(name) + '</b></span>',
          }),
        }).on('click', select).addTo(this.labels);
        marker.getElement().setAttribute('aria-label', 'Select ' + title);
      }
    });
  }
}
