'use strict';
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const icon = (name) => `<svg class="ico" aria-hidden="true"><use href="icons.svg#${name}"/></svg>`;
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const mobile = () => matchMedia('(max-width:760px)').matches;
const labels = {
  Learning: 'graduation-cap',
  Social: 'users-round',
  Wellness: 'heart-pulse',
  Arts: 'drama',
  Campus: 'landmark',
  City: 'compass',
};
let directory, campusLayer, clock, date, shortDate, zoneAbbr;
const format = (options) => new Intl.DateTimeFormat('en-US', { timeZone: region?.timezone || 'America/New_York', ...options });
const at = (s) => clock.format(new Date(s)).replace(':00 ', ' ');
const dateKey = (value) => {
  const parts = format({ year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(value);
  return ['year', 'month', 'day'].map((key) => parts.find((p) => p.type === key).value).join('-');
};
function initTime() {
  clock = format({ hour: 'numeric', minute: '2-digit' });
  date = format({ month: 'short', day: 'numeric', weekday: 'short' });
  shortDate = format({ month: 'short', day: 'numeric' });
  zoneAbbr = format({ timeZoneName: 'short' }).formatToParts(new Date()).find((p) => p.type === 'timeZoneName').value;
  $('#tz').textContent = zoneAbbr;
}
const dayAfter = (key) => new Date(Date.parse(key + 'T12:00:00Z') + 86400000).toISOString().slice(0, 10);
const state = { place: 'all', includeCity: false, food: 'all', interest: 'all', date: 'all', q: '', saved: false };
const NO_EVENTS = 'No events here yet';
// After three days without a refresh the published snapshot is treated as unavailable.
const SNAPSHOT_LIMIT = 3 * 86400000;
const km = (a, b) => L.latLng(a).distanceTo(L.latLng(b)) / 1000;
const miles = (k) => k * 0.621371;
const distanceLabel = (k) => (k < 0.15 ? 'Steps away' : miles(k).toFixed(miles(k) < 10 ? 1 : 0) + ' mi');
// A city covers a point a little beyond the radius its events are drawn from.
const covers = (r, p) => r && p && km(p, r.center) <= r.radius + 25;
let regions = [],
  region = null,
  me = null;
let data,
  offline = false,
  results = [],
  chosen,
  popup,
  userPoint,
  due,
  pending,
  toastTimer;
let saved = new Set();
try {
  saved = new Set(JSON.parse(localStorage.getItem('edu-saved-v1') || '[]'));
} catch {}
$$('[data-i]').forEach((i) => (i.outerHTML = icon(i.dataset.i)));

const map = L.map('map', {
  zoomControl: false,
  zoomSnap: 0.25,
  minZoom: 3,
  maxZoom: 19,
  attributionControl: true,
}).setView([39.5, -96], 4);
map.attributionControl.setPrefix(false);
// School colors come only from the campus layer, so clearing a selection is unambiguous.
const KEEP =
  /^(background|park|water|waterway|landuse_residential|landcover_wood|building|highway_minor|highway_major_(casing|inner|subtle)|highway_motorway_(casing|inner|subtle)|highway-name-major|label_(town|city|city_capital|state)|water_name_(point|line)_label)$/;
const PAINT = {
  background: { 'background-color': '#f5f3ec' },
  park: { 'fill-color': '#c8e6b4' },
  landcover_wood: { 'fill-color': '#b9dca3' },
  water: { 'fill-color': '#a6d0f2' },
  waterway: { 'line-color': '#a6d0f2' },
  landuse_residential: { 'fill-color': '#efebe2' },
  building: { 'fill-color': '#e6e0d4', 'fill-outline-color': '#d8d0c1' },
  highway_minor: { 'line-color': '#ffffff', 'line-opacity': 0.8 },
  highway_major_casing: { 'line-color': '#e0d6c3' },
  highway_major_inner: { 'line-color': '#ffffff' },
  highway_motorway_casing: { 'line-color': '#e9c46a' },
  highway_motorway_inner: { 'line-color': '#fbe3a0' },
};
// Extra fills the light style leaves out, drawn just above the land.
const EXTRA = [
  ['landcover_grass', 'landcover', ['==', ['get', 'class'], 'grass'], '#d3ebc2'],
  ['landuse_pitch', 'landuse', ['match', ['get', 'class'], ['pitch', 'track', 'stadium'], true, false], '#cfe8bd'],
  ['landuse_cemetery', 'landuse', ['==', ['get', 'class'], 'cemetery'], '#d7e6c6'],
  ['landuse_hospital', 'landuse', ['==', ['get', 'class'], 'hospital'], '#f8e1e1'],
];
function simplify(style) {
  const source = style.layers.find((l) => l.id === 'park').source;
  const layers = style.layers.filter((layer) => KEEP.test(layer.id));
  for (const layer of layers) Object.assign((layer.paint ||= {}), PAINT[layer.id] || {});
  for (const layer of layers) {
    if (layer.id.startsWith('label_')) layer.maxzoom = 13;
  }
  const minor = layers.find((l) => l.id === 'highway_minor');
  if (minor) minor.minzoom = 15;
  const at = layers.findIndex((l) => l.id === 'park');
  layers.splice(
    at,
    0,
    ...EXTRA.map(([id, layer, filter, color]) => ({
      id,
      type: 'fill',
      source,
      'source-layer': layer,
      filter,
      paint: { 'fill-color': color },
    })),
  );
  style.layers = layers;
  return style;
}
const ATTRIBUTION =
  '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> · © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>';
fetch('https://tiles.openfreemap.org/styles/positron', { signal: AbortSignal.timeout(11000) })
  .then((r) => (r.ok ? r.json() : Promise.reject()))
  .then((style) => L.maplibreGL({ style: simplify(style), attribution: ATTRIBUTION, interactive: false }).addTo(map))
  .catch(() => {
    // Keep Leaflet outlines and pins usable when WebGL is unavailable.
    const layer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 19,
    }).addTo(map);
    layer.once('tileerror', () => toast('Basemap unavailable. Campus and event markers are still visible.'));
  });
const pins = L.layerGroup().addTo(map);
campusLayer = new CampusLayer(map, selectCampus);
$('#key').ontoggle = () => campusLayer.positionLabels();
const lngLat = (e) => [e.lat, e.lng];
// One color per answer to “is there food?”. A grouped pin takes the best offer inside it.
const tones = ['free', 'provided', 'other'];
const foodTone = (e) => (e.food === 'Free food' ? 'free' : e.food ? 'provided' : 'other');
// What the listing says is on offer: [label, icon, what the dish usually contains].
// Allergens describe the typical recipe, not anything the organizer confirmed.
const foodInfo = {
  pizza: ['Pizza', 'pizza', ['wheat', 'milk']],
  burgers: ['Burgers', 'hamburger', ['wheat']],
  tacos: ['Tacos', 'taco', []],
  sandwiches: ['Sandwiches', 'sandwich', ['wheat']],
  bbq: ['BBQ', 'beef', []],
  chicken: ['Chicken', 'drumstick', []],
  sushi: ['Sushi', 'fish', ['fish', 'soy']],
  noodles: ['Noodles & soup', 'soup', []],
  salad: ['Salad', 'salad', []],
  breakfast: ['Breakfast', 'egg-fried', ['egg']],
  bagels: ['Bagels', 'donut', ['wheat']],
  donuts: ['Donuts', 'donut', ['wheat', 'milk', 'egg']],
  pastries: ['Pastries', 'croissant', ['wheat', 'milk', 'egg']],
  cookies: ['Cookies', 'cookie', ['wheat', 'milk', 'egg']],
  desserts: ['Desserts', 'cake-slice', ['wheat', 'milk', 'egg']],
  'ice cream': ['Ice cream', 'ice-cream-cone', ['milk']],
  candy: ['Candy', 'candy', []],
  popcorn: ['Popcorn', 'popcorn', []],
  fruit: ['Fruit', 'apple', []],
  snacks: ['Snacks', 'popcorn', []],
  boba: ['Boba', 'cup-soda', ['milk']],
  samples: ['Food samples', 'utensils', []],
  patties: ['Patties', 'utensils', []],
  matcha: ['Matcha', 'coffee', []],
  coffee: ['Coffee & tea', 'coffee', []],
  cocoa: ['Hot chocolate', 'coffee', []],
  cider: ['Cider', 'cup-soda', []],
  refreshments: ['Refreshments', 'utensils', []],
  drinks: ['Drinks', 'cup-soda', []],
  meal: ['Meal', 'utensils', []],
};
const dietIcons = { Vegetarian: 'leaf', Vegan: 'vegan', 'Gluten-free': 'wheat' };
const menuOf = (e) => (e.foods || []).filter((f) => foodInfo[f]);
const foodIcon = (e) => foodInfo[menuOf(e)[0]]?.[1] || 'utensils';
// "Free pizza & cookies", "Coffee & tea provided", or the plain label.
function foodPhrase(e) {
  const names = menuOf(e).filter((f) => f !== 'meal').map((f) => foodInfo[f][0]);
  if (!names.length) return e.food;
  const lower = (n) => (n === 'BBQ' ? n : n.toLowerCase());
  const [first, second] = names;
  const list = names.length > 2 ? `${first}, ${lower(second)} +${names.length - 2}`
    : second ? `${first}${first.includes('&') || second.includes('&') ? ', ' : ' & '}${lower(second)}` : first;
  return e.food === 'Free food' ? 'Free ' + lower(list) : list + ' provided';
}
function menuHTML(e) {
  const foods = menuOf(e);
  const chips = foods.map((f) => `<span class="dish">${icon(foodInfo[f][1])}${esc(foodInfo[f][0])}</span>`)
    .concat((e.diets || []).map((d) => `<span class="dish diet">${dietIcons[d] ? icon(dietIcons[d]) : ''}${esc(d)}</span>`));
  const allergens = [...new Set(foods.flatMap((f) => foodInfo[f][2]))];
  return (chips.length ? `<span class="menu">${chips.join('')}</span>` : '') +
    `<small class="allergy">${allergens.length ? `${foods.length > 1 ? 'These foods often contain' : 'Usually contains'} ${allergens.join(', ')}. ` : ''}Check ingredients with the organizer if you have allergies.</small>`;
}
function toast(text) {
  clearTimeout(toastTimer);
  $('#toast').hidden = false;
  $('#toast').textContent = text;
  toastTimer = setTimeout(() => ($('#toast').hidden = true), 4200);
}
function fit(includeOutliers = false) {
  const size = map.getSize();
  if (!region || size.x < 1 || size.y < 1) return;
  const bounds = L.latLngBounds([]);
  if (campusLayer.bounds?.isValid()) bounds.extend(campusLayer.bounds);
  const selected = region.school || directory.byId.get(region.campuses[state.place]);
  // Focus on campus when a school's calendar includes distant satellite venues.
  // The Fit button explicitly includes every result.
  const focusCampuses = state.place === 'all' && !state.saved && !state.q &&
    state.food === 'all' && state.interest === 'all' && state.date === 'all';
  for (const event of results) {
    if (!includeOutliers && focusCampuses && !region.school && event.campus === 'City') continue;
    if (region.school && region.calendarId) {
      if (includeOutliers || !focusCampuses || km(selected.center, lngLat(event)) <= 2.3) bounds.extend(lngLat(event));
      continue;
    }
    if (includeOutliers || !selected || km(selected.center, lngLat(event)) <= 2.3) bounds.extend(lngLat(event));
  }
  if (!bounds.isValid()) return map.setView(region.center, zoomFor(region), { animate: false });
  const compact = size.y < 370;
  const key = $('#key');
  const left = key.open && key.offsetParent && size.x > 625 ? key.offsetWidth + 32 : compact ? 22 : 50;
  map.fitBounds(bounds, {
    paddingTopLeft: [left, compact ? Math.min(66, size.y * 0.30) : 95],
    paddingBottomRight: [compact ? 51 : 76, compact ? 28 : 70],
    maxZoom: selected ? 16.5 : 16, animate: false,
  });
  campusLayer.positionLabels();
}
function setLayout(mode) {
  document.body.classList.toggle('full', mode === 'full');
  document.body.classList.toggle('list', mode === 'list');
  $('#toggle').innerHTML = mode === 'full' ? icon('list') + 'List' : icon('map') + 'Map';
  map.invalidateSize({ animate: false });
}
$('#toggle').onclick = () => {
  map.closePopup();
  setLayout(document.body.classList.contains('full') ? 'list' : 'full');
  fit();
};
$('#fit').onclick = () => {
  map.closePopup();
  fit(true);
};
$('#plus').onclick = () => map.zoomIn();
$('#minus').onclick = () => map.zoomOut();
function showMe(p) {
  me = p;
  if (userPoint) userPoint.remove();
  userPoint = L.circleMarker(p, {
    radius: 8,
    color: '#fff',
    fillColor: '#3478e2',
    fillOpacity: 1,
    weight: 3,
  })
    .addTo(map)
    .bindTooltip('You are here');
}
// Resolves with [lat, lng] or rejects with a sentence to show.
function whereAmI() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject('Location isn’t available in this browser.');
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve([coords.latitude, coords.longitude]),
      (error) =>
        reject(
          error.code === 1
            ? 'Location is blocked. Allow it in your browser settings, or search for a city.'
            : 'Couldn’t find your location. Try again or search for a city.',
        ),
      { timeout: 9000, maximumAge: 300000 },
    );
  });
}
function nearest(p) {
  return regions.map((r) => ({ r, d: km(p, r.center) })).sort((a, b) => a.d - b.d)[0];
}
$('#locate').onclick = async () => {
  let p;
  try {
    p = await whereAmI();
  } catch (message) {
    return toast(message);
  }
  showMe(p);
  if (covers(region, p)) {
    map.setView(p, 15);
    return render(false);
  }
  const close = nearest(p);
  if (close && covers(close.r, p)) {
    toast('Showing events in ' + close.r.name + '.');
    return setRegion(close.r.id);
  }
  toast(
    close
      ? `No covered city near you yet. The closest is ${close.r.name}, ${Math.round(miles(close.d))} mi away.`
      : 'No covered city near you yet.',
  );
};
function saveButton(e) {
  const on = saved.has(e.id);
  return `<button class="save" data-save="${e.id}" aria-pressed="${on}" aria-label="${on ? 'Unsave' : 'Save'} ${esc(e.title)}">${icon('bookmark')}</button>`;
}
function when(e, detailed = false) {
  const day = e.start.slice(0, 10);
  const key =
    day < data.today && e.end ? 'Ongoing' : day === data.today ? 'Today' : day === dayAfter(data.today) ? 'Tomorrow' : date.format(new Date(e.start));
  const t = e.allDay
    ? 'All day'
    : at(e.start) +
      (detailed && e.end
        ? ' – ' + (e.end.slice(0, 10) !== day ? shortDate.format(new Date(e.end)) + ' ' : '') + at(e.end)
        : '');
  if (!detailed && day < data.today && e.end) {
    const last = e.end.startsWith(e.end.slice(0, 10) + 'T00:00') ? new Date(Date.parse(e.end) - 1) : new Date(e.end);
    return 'Ongoing · Through ' + shortDate.format(last);
  }
  if (detailed && e.allDay && e.end && dayAfter(day) < e.end.slice(0, 10)) {
    return `${date.format(new Date(e.start))} – ${shortDate.format(new Date(Date.parse(e.end) - 1))} · All day`;
  }
  return `${detailed ? date.format(new Date(e.start)) : key} · ${t}${detailed && !e.allDay ? ' ' + zoneAbbr : ''}`;
}
const typeIcon = (e) => (e.food ? foodIcon(e) : labels[e.category]);
function thumb(e) {
  return `<span class="thumb ${e.food ? 'meal ' + foodTone(e) : ''}">${icon(typeIcon(e))}${e.image ? `<img alt="" referrerpolicy="no-referrer" loading="lazy" src="${esc(e.image.replaceAll('\\,', ','))}">` : ''}</span>`;
}
document.addEventListener(
  'error',
  (e) => {
    if (e.target.matches?.('.thumb img')) e.target.remove();
  },
  true,
);
function tags(e) {
  const food = e.food ? `<span class="tag meal ${foodTone(e)}">${icon(foodIcon(e))}${esc(foodPhrase(e))}</span>` : '';
  const topics = (e.tags || []).length ? e.tags.slice(0, food ? 1 : 2) : food || e.category === e.campus ? [] : [e.category];
  return `<span class="tags">${food}${topics.map((t) => `<span class="tag ${esc(t)}">${esc(t)}</span>`).join('')}<span class="tag${e.campus === 'City' ? ' civic' : ''}">${e.campus === 'City' ? icon('compass') + 'City' : esc(e.campus)}</span></span>`;
}
const place = (e) =>
  `<span class="place">${icon('map-pin')}<span>${esc(e.venue)}</span>${me && covers(region, me) ? `<em>${distanceLabel(km(me, lngLat(e)))}</em>` : ''}</span>`;
function card(e) {
  return `<article class="event ${chosen === e.id ? 'chosen' : ''}" id="e-${e.id}"><button class="open" data-show="${e.id}">${thumb(e)}
  <span class="copy"><span class="when">${when(e)}</span><span class="title">${esc(e.title)}</span>${place(e)}${tags(e)}</span></button>${saveButton(e)}</article>`;
}
function drawPins() {
  pins.clearLayers();
  const groups = [];
  const centers = campusLayer?.overview() ? campusLayer.campuses.map(({ center }) => map.latLngToLayerPoint(center)) : [];
  const spacing = centers.length ? 62 : 43;
  for (const e of results) {
    const p = map.latLngToLayerPoint(lngLat(e));
    const group = groups.find((g) => g.point.distanceTo(p) < spacing);
    if (group) group.rows.push(e);
    else groups.push({ point: p, rows: [e] });
  }
  for (const { rows } of groups) {
    // A cluster still sits on a real venue. Prefer a venue away from a school anchor.
    const clear = centers.length && rows.find((item) => {
      const p = map.latLngToLayerPoint(lngLat(item));
      return centers.every((center) => center.distanceTo(p) > 24);
    });
    const e = rows.find((item) => item.id === chosen) || clear || rows[0];
    const tone = tones.find((t) => rows.some((row) => foodTone(row) === t));
    const mixed = rows.some((row) => row.lat !== e.lat || row.lng !== e.lng);
    const desc =
      e.venue +
      (rows.length > 1 ? ' · ' + rows.length + ' events' + (mixed ? ' in this area' : '') : ' · ' + e.title);
    const marker = L.marker(lngLat(e), {
      title: desc,
      alt: desc,
      riseOnHover: true,
      zIndexOffset: tone === 'other' ? 0 : 300,
      icon: L.divIcon({
        className: chosen === e.id ? 'event-pin selected' : 'event-pin marker',
        iconSize: [30, 30],
        iconAnchor: [15, 15],
        html: `<div class="pin ${tone}">${rows.length > 1 ? rows.length : e.food ? icon(foodIcon(e)) : ''}</div>`,
      }),
    }).addTo(pins);
    marker.getElement().setAttribute('aria-label', desc);
    marker.on('click', () => openEvent(e, rows));
  }
  campusLayer.positionLabels();
}
map.on('zoomend', drawPins);
map.on('resize', () => {
  if (!region) return;
  drawSchools();
  for (const button of $$('#campus [data-place]')) {
    const active = button.dataset.place === state.place;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', active);
  }
});
map.on('popupclose', () => {
  chosen = null;
  $$('.chosen').forEach((row) => row.classList.remove('chosen'));
  drawPins();
});
function popupHTML(e, group) {
  const index = group.findIndex((x) => x.id === e.id);
  const pages =
    group.length > 1
      ? `<div class="row"><button data-step="-1" aria-label="Previous event">${icon('chevron-left')}</button>${index + 1} / ${group.length}<button data-step="1" aria-label="Next event">${icon('chevron-right')}</button></div>`
      : `<strong>${esc(e.campus)}${e.category === e.campus ? ' event' : ' · ' + esc(e.category)}</strong>`;
  const overview =
    e.summary || `${e.category} event at ${e.venue}. Check the listing for opening hours and access details.`;
  const snippet = overview.length > 155 ? overview.slice(0, 155).replace(/\s+\S*$/, '') + '…' : overview;
  const food = e.food
    ? `<div class="offer"><p><b>${esc(e.food)}.</b> ${esc(e.foodNote || '')} ${e.food === 'Food provided' ? 'Price not specified.' : ''}</p>${menuHTML(e)}</div>`
    : '';
  const host = e.host ? `<span class="host">${icon('users-round')}<span>Hosted by <b>${esc(e.host)}</b></span></span>` : '';
  return `<section class="pop">
    <div class="foot">${pages}${saveButton(e)}<button data-dismiss aria-label="Close event">${icon('x')}</button></div>
    <div class="pop-top">${thumb(e)}<div><h3 title="${esc(e.title)}">${esc(e.title)}</h3>${tags(e)}</div></div>
    <span class="stamp">${icon('clock-3')}${when(e, true)}</span>${place(e)}${host}
    <p>${esc(snippet)}</p>${food}<small>Source · ${esc(e.source)}</small>
    <div class="row"><a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">View event ${icon('arrow-up-right')}</a>
    <a href="https://www.google.com/maps/dir/?api=1&amp;destination=${e.lat},${e.lng}&amp;travelmode=walking" target="_blank" rel="noopener noreferrer" aria-label="Walking directions" title="Walking directions">${icon('navigation')}</a></div></section>`;
}
function openEvent(e, group = null) {
  if (!e) return;
  map.closePopup();
  if (mobile()) setLayout('full');
  chosen = e.id;
  const origin = map.latLngToLayerPoint(lngLat(e));
  group ||= results.filter((x) => origin.distanceTo(map.latLngToLayerPoint(lngLat(x))) < 43);
  const row = $('#e-' + e.id);
  row?.classList.add('chosen');
  if (row && !mobile()) row.scrollIntoView({ block: 'nearest' });
  drawPins();
  const height = map.getSize().y;
  const compact = height < 535;
  if (mobile() || !map.getBounds().contains(lngLat(e)))
    map.panTo(map.unproject(map.project(lngLat(e)).subtract([0, compact ? 0 : 145])), { animate: false });
  popup = L.popup({
    closeButton: false,
    maxWidth: 310,
    autoPanPaddingTopLeft: [14, mobile() ? 10 : 79],
    autoPanPaddingBottomRight: mobile() ? [14, 65] : [78, 20],
    offset: [0, compact ? Math.floor(height / 2) - 20 : -14],
  })
    .setLatLng(lngLat(e))
    .setContent(popupHTML(e, group))
    .openOn(map);
  const node = popup.getElement();
  node.querySelector('[data-dismiss]').onclick = () => map.closePopup();
  node.querySelectorAll('[data-step]').forEach(
    (b) =>
      (b.onclick = () => {
        const next = (group.indexOf(e) + Number(b.dataset.step) + group.length) % group.length;
        openEvent(group[next], group);
      }),
  );
  node.querySelector('[data-save]').onclick = () => save(e.id);
}
function save(id) {
  if (saved.has(id)) saved.delete(id);
  else saved.add(id);
  try {
    localStorage.setItem('edu-saved-v1', JSON.stringify([...saved]));
  } catch {
    toast('Saved for this session only.');
  }
  if (state.saved && !saved.has(id)) {
    render();
    return;
  }
  const e = data.events.find((item) => item.id === id);
  $$('[data-save="' + id + '"]').forEach((b) => {
    b.setAttribute('aria-pressed', saved.has(id));
    b.setAttribute('aria-label', (saved.has(id) ? 'Unsave ' : 'Save ') + e.title);
  });
  $('#saveCount').textContent = data?.events.filter((e) => saved.has(e.id)).length || 0;
}
$('#feed').onclick = (e) => {
  const item = e.target.closest('button');
  if (!item) return;
  if (item.hasAttribute('data-all-free')) return selectCampus('all');
  if (item.hasAttribute('data-sources')) return $('#status').click();
  if (item.hasAttribute('data-guide')) {
    panel('Campus guide', guideHTML());
    $('#contents').onclick = (click) => {
      const target = click.target.closest('button');
      if (target) pickEntry(target);
    };
    return;
  }
  if (item.dataset.save) save(item.dataset.save);
  if (item.dataset.show) openEvent(results.find((x) => x.id === item.dataset.show));
  if (item.dataset.clear !== undefined) reset();
  if (item.dataset.cities !== undefined) welcome();
  if (item.dataset.region) setRegion(item.dataset.region);
  if (item.dataset.school) openSchool(Number(item.dataset.school));
  if (item.dataset.retry !== undefined) update(true);
};
// City listings may be shared across campuses. Test the actual venue against
// the chosen campus so a school never inherits another school's event label.
function activeSchool() {
  return region && directory.byId.get(region.campuses[state.place]);
}
function inScope(e) {
  if (state.place === 'all' || state.place === e.campus) return true;
  const school = activeSchool();
  return !!(state.includeCity && school && e.campus === 'City' &&
    km(school.center, lngLat(e)) <= region.cityRadiusKm);
}
function currentSources() {
  return (data?.sources || []).filter((s) => !s.campus || state.place === 'all' ||
    s.campus === state.place || (state.includeCity && s.campus === 'City'));
}
function cityOption() {
  const button = $('#includeCity');
  const school = activeSchool();
  button.hidden = !(school && region.cityRadiusKm && !region.school);
  if (button.hidden) return;
  button.setAttribute('aria-pressed', state.includeCity);
  button.querySelector('span').textContent = `Include city events within ${Math.round(miles(region.cityRadiusKm))} mi`;
}
$('#includeCity').onclick = () => {
  state.includeCity = !state.includeCity;
  writeSelection();
  filtered();
};
function matchesFilters(e) {
  const day = ['today', 'now'].includes(state.date)
    ? data.today
    : state.date === 'tomorrow'
      ? dayAfter(data.today)
      : state.date;
  if (
    day !== 'all' &&
    (e.start.slice(0, 10) > day ||
      (e.end || e.start).slice(0, 10) < day ||
      (e.end?.startsWith(day + 'T00:00') && e.start.slice(0, 10) !== day))
  )
    return false;
  if (
    state.date === 'now' &&
    !(Date.parse(e.start) <= Date.parse(data.now) && e.end && Date.parse(e.end) > Date.parse(data.now))
  )
    return false;
  if (state.saved && !saved.has(e.id)) return false;
  if (state.interest !== 'all' && !(e.tags || []).includes(state.interest)) return false;
  if (state.food === 'free' && e.food !== 'Free food') return false;
  if (state.food === 'provided' && !e.food) return false;
  return (
    !state.q ||
    [e.title, e.venue, e.summary, e.category, e.food, e.campus, e.source, e.host, ...(e.tags || []),
      ...menuOf(e).map((f) => foodInfo[f][0]), ...(e.diets || [])]
      .join(' ')
      .toLowerCase()
      .includes(state.q)
  );
}
function render(recenter = true) {
  if (!region) return;
  if (recenter) map.closePopup();
  $('#saved').setAttribute('aria-pressed', state.saved);
  $('#saveCount').textContent = data?.events.filter((e) => saved.has(e.id)).length || 0;
  $('h1').textContent = region.directoryOnly ? 'Campus guide' : state.saved ? 'Saved events' : state.place === 'City' ? 'City events' : region.school ? 'Nearby events' : 'Explore events';
  $('#topics span').textContent = state.interest === 'all' ? 'Topics' : state.interest;
  $('#topics').classList.toggle('active', state.interest !== 'all');
  $('#topics').setAttribute('aria-pressed', state.interest !== 'all');
  drawSchools();
  cityOption();
  for (const [key, attr] of [
    ['date', 'date'],
    ['place', 'place'],
    ['food', 'food'],
    ['interest', 'interest'],
  ]) {
    $$('[data-' + attr + ']').forEach((b) => {
      const active = b.dataset[attr] === state[key];
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', active);
    });
  }
  const custom = /^\d/.test(state.date);
  $('#choose').classList.toggle('active', custom);
  $('#choose').innerHTML = custom
    ? shortDate.format(new Date(state.date + 'T12:00:00Z'))
    : icon('calendar-days');
  if (region.directoryOnly) return renderGuide(recenter);
  if (!data) {
    if (recenter) fit();
    return;
  }
  results = data.events
    .filter((e) => inScope(e) && matchesFilters(e))
    .sort((a, b) => tones.indexOf(foodTone(a)) - tones.indexOf(foodTone(b)) ||
      Number(a.campus === 'City') - Number(b.campus === 'City') ||
      Number(a.start.slice(0, 10) < data.today) - Number(b.start.slice(0, 10) < data.today) || Date.parse(a.start) - Date.parse(b.start));
  if (chosen && !results.some((r) => r.id === chosen)) map.closePopup();
  const sources = currentSources();
  const loading = sources.some((s) => s.loading);
  showSync(sources);
  $('#count').textContent =
    results.length + ' event' + (results.length === 1 ? '' : 's') + (state.date === 'now' ? ' now' : '');
  const unavailable = sources.length > 0 && sources.every((s) => s.error && !s.updated);
  const filtered = state.food !== 'all' || state.interest !== 'all' || state.place !== 'all' || state.q;
  const none = loading
    ? 'Checking calendars…'
    : unavailable
      ? 'Calendars unavailable'
      : state.place !== 'all' && !data.events.some(inScope)
        ? `No upcoming listings for ${esc(state.place)}`
      : !data.events.length
        ? NO_EVENTS
        : state.food === 'free'
          ? 'No confirmed free food'
          : state.saved
            ? 'No matching saved events'
            : 'No matching events';
  const expandFree = !results.length && state.food === 'free' && state.place !== 'all' &&
    !region.school && data.events.some(matchesFilters);
  const msg = loading
    ? 'Looking for events with public locations.'
    : expandFree
      ? 'Other locations in this city have free food matching your filters.'
      : unavailable
      ? 'Try refreshing in a minute.'
      : state.place !== 'all' && !data.events.some(inScope)
        ? state.place === 'City' ? 'Check the public city calendars or try all events.'
          : 'The campus is still on the map. Check the public calendar or try all campuses.'
      : !data.events.length
        ? region.calendarId ? 'No matching listings within 5 miles. Open the campus guide to check the school’s calendar.'
          : `None of ${esc(region.name)}’s calendars list an upcoming in-person event with a location.`
        : state.food === 'free'
          ? 'Try Any food to include events that don’t list a price, or pick another day.'
          : state.saved
            ? 'Use the bookmark on an event to keep it here.'
            : 'Try another day, or turn off a filter.';
  const actions = loading
    ? ''
    : (expandFree ? '<button data-all-free>See free food across the city</button>' : '') +
      '<button data-sources>Public calendars</button>' + (filtered || state.saved || state.date !== 'all' ? '<button data-clear>Show all events</button>' : '') +
      (!data.events.length || !filtered ? '<button data-cities>Choose a city or school</button>' : '');
  const visible = [];
  const repeats = new Set();
  for (const e of results) {
    const key = JSON.stringify([e.title, e.venue, e.campus]);
    if (state.date === 'all' && !state.saved && e.allDay && repeats.has(key) && e.id !== chosen) continue;
    if (e.allDay) repeats.add(key);
    visible.push(e);
  }
  if (visible.length !== results.length)
    $('#count').textContent = visible.length + ' listings · ' + results.length + ' sessions';
  const notice = region.calendarId
    ? `<button class="nearby-summary" data-guide>${icon('graduation-cap')}<span>Within 5 mi of <b>${esc(region.school.name)}</b> · Nearby calendars only</span>${icon('info')}</button>`
    : '';
  $('#feed').innerHTML = notice + (results.length
    ? visible.map(card).join('')
    : `<div class="empty"><b>${none}</b>${msg}<span class="row">${actions}${unavailable ? '<button data-retry>Retry</button>' : ''}</span></div>`);
  if (recenter) {
    $('#feed').scrollTop = 0;
    fit();
  }
  drawPins();
}
function reset() {
  Object.assign(state, { place: 'all', includeCity: false, food: 'all', interest: 'all', date: 'all', q: '', saved: false });
  $('#eventSearch').value = '';
  writeSelection();
  render();
}
function filtered() {
  render();
  if (document.body.classList.contains('full') && !results.length)
    toast('No matches. Try another day or switch to List.');
}
$$('[data-date]').forEach(
  (b) =>
    (b.onclick = () => {
      state.date = b.dataset.date;
      filtered();
    }),
);
$('#food').onclick = (e) => {
  const food = e.target.closest('[data-food]')?.dataset.food;
  if (!food) return;
  state.food = state.food === food ? 'all' : food;
  writeSelection();
  filtered();
};
const topics = {
  all: 'layers-2', Networking: 'users-round', Career: 'sparkles', Talks: 'graduation-cap',
  Social: 'music', Arts: 'drama', Wellness: 'heart-pulse',
};
$('#topics').onclick = () => {
  panel('Event topics', `<div class="options">${Object.entries(topics).map(([name, symbol]) =>
    `<button data-interest="${name}" aria-pressed="${state.interest === name}">${icon(symbol)}${name === 'all' ? 'All topics' : name}${state.interest === name ? icon('check') : ''}</button>`).join('')}</div>`);
  $('#contents').onclick = (e) => {
    const topic = e.target.closest('[data-interest]')?.dataset.interest;
    if (!topic) return;
    state.interest = topic === state.interest ? 'all' : topic;
    $('#panel').close();
    filtered();
  };
};

function writeSelection() {
  if (!region) return;
  const params = new URLSearchParams();
  if (region.school) {
    params.set('school', region.school.id);
    if (state.place === 'City') params.set('campus', 'City');
  }
  else {
    params.set('city', region.id);
    if (state.place !== 'all') params.set('campus', state.place);
  }
  if (state.includeCity) params.set('nearby', '1');
  if (state.food === 'free') params.set('food', 'free');
  history.replaceState(null, '', '?' + params);
}

function selectCampus(name) {
  if (!region || region.directoryOnly) return;
  if (name === state.place && name !== 'all') name = 'all';
  state.place = name;
  state.includeCity = false;
  writeSelection();
  filtered();
  const selected = $('#campus .active');
  if (selected) selected.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

const colorDot = (name) => region.campuses[name]
  ? `<span class="school-dot" style="background:${campusColor(region, name)}"></span>` : '';
function campusOptions() {
  return ['all', ...(region.school ? [] : region.schools), ...(region.cityRadiusKm ? ['City'] : [])];
}
function drawSchools() {
  // A quiet day on the calendar never removes a campus or changes the selection.
  campusLayer.display(region, state.place, directory);
  const bar = $('#schoolBar');
  bar.hidden = false;
  // Keep All, City and the active campus reachable without horizontal scrolling.
  const isCompact = mobile() || map.getSize().x < 620;
  const max = isCompact ? (region.id === 'pittsburgh' ? 2 : 1) : 3;
  const visible = region.schools.slice(0, max);
  if (region.schools.includes(state.place) && !visible.includes(state.place)) visible[max - 1] = state.place;
  const choices = campusOptions().filter((name) => !region.schools.includes(name) || visible.includes(name));
  const key = JSON.stringify([region.id, choices]);
  if (bar.dataset.area !== key) {
    bar.dataset.area = key;
    const schoolButton = region.school
      ? `<button id="changeSchool">${icon('graduation-cap')}<span>${esc(region.school.name)}</span>${icon('chevron-down')}</button>`
      : '';
    const toggles = region.directoryOnly || (region.school && !region.cityRadiusKm)
      ? '' : choices.map((name) =>
        `<button data-place="${esc(name)}" title="${esc(directory.byId.get(region.campuses[name])?.name || (name === 'all' ? 'All events' : 'City events near campus'))}">${name === 'City' ? icon('compass') : colorDot(name)}<span>${name === 'all' ? 'All' : esc(name)}</span></button>`).join('');
    $('#campus').innerHTML = schoolButton + toggles;
    $('#campus').scrollLeft = 0;
    $('#moreCampuses').hidden = region.directoryOnly || region.schools.length <= max;
  }
}

$('#campus').onclick = (e) => {
  const button = e.target.closest('button');
  if (!button) return;
  if (button.id === 'changeSchool') return welcome();
  selectCampus(button.dataset.place);
};
$('#moreCampuses').onclick = () => {
  const entries = campusOptions().map((name) => {
    const count = data?.events.filter((e) => name === 'all' || e.campus === name).length;
    const full = name === 'City' ? `Within ${Math.round(miles(region.cityRadiusKm))} mi of a campus`
      : directory.byId.get(region.campuses[name])?.name;
    return `<button class="pick" data-place="${esc(name)}" aria-pressed="${name === state.place}">
      <b>${colorDot(name)}${name === 'all' ? 'All events' : name === 'City' ? 'City events' : esc(name)}</b>
      ${full && full !== name ? `<small>${esc(full)}</small>` : ''}
      <span>${count != null ? count : ''}${name === state.place ? icon('check') : ''}</span></button>`;
  });
  panel(`Campuses in ${region.name}`, entries.join(''));
  $('#contents').onclick = (e) => {
    const name = e.target.closest('[data-place]')?.dataset.place;
    if (!name) return;
    $('#panel').close();
    if (name !== state.place) selectCampus(name);
  };
};
$('#saved').onclick = () => {
  if (!region || region.directoryOnly) return;
  const savedOnly = !state.saved;
  Object.assign(state, { food: 'all', interest: 'all', date: 'all', q: '', saved: savedOnly });
  writeSelection();
  $('#eventSearch').value = '';
  if (mobile()) setLayout('list');
  render();
};

function panel(title, body, mode = '') {
  const dialog = $('#panel');
  dialog.className = mode;
  $('#panelTitle').textContent = title;
  $('#contents').onclick = null;
  $('#contents').innerHTML = body;
  $('#quickPick').hidden = true;
  dialog.showModal();
  dialog.scrollTop = 0;
  $('#panelTitle').focus({ preventScroll: true });
}
$('#close').onclick = () => $('#panel').close();
$('#choose').onclick = () => {
  if (!data) return toast('Connecting to calendars…');
  panel(
    'Choose a date',
    `<form><label>${esc(region.name)} time (${zoneAbbr})<input type="date" required min="${data.today}" max="${data.last}" value="${/^\d/.test(state.date) ? state.date : data.today}"></label><button class="cta">Show events</button></form>`,
  );
  $('#contents form').onsubmit = (e) => {
    e.preventDefault();
    state.date = $('#contents form input').value;
    $('#panel').close();
    render();
  };
};

function lastChecked(value) {
  if (!value) return 'Not checked';
  const minutes = Math.floor((Date.now() - new Date(value).getTime()) / 60000);
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)} hr ago`;
  return shortDate.format(new Date(value)) + ' · ' + at(value);
}

function showSync(sources) {
  const loading = sources.some((s) => s.loading);
  const failed = sources.some((s) => s.error);
  const latest = Math.max(...sources.filter((s) => s.updated).map((s) => Date.parse(s.updated)));
  const stale = Number.isFinite(latest) && Date.now() - latest > 90 * 60000;
  $('#sync').textContent = offline ? 'Offline · cached' : loading ? 'Checking…'
    : !Number.isFinite(latest) ? 'Unavailable' : failed ? 'Partial data'
    : (stale ? 'Delayed · ' : '') + lastChecked(latest);
  $('#status').classList.toggle('warn', offline || failed || stale);
}

function sourcePanel() {
  if (!region || region.directoryOnly) return;
  const counts = new Map();
  for (const e of data?.events || []) {
    if (inScope(e)) counts.set(e.source, (counts.get(e.source) || 0) + 1);
  }
  const channels = Object.entries(region.channels || {})
    .filter(([name]) => state.place === 'all' || state.place === name)
    .flatMap(([name, links]) => links.map(([label, url]) =>
      `<div class="line"><a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}${icon('external-link')}</a><small>${esc(name)}</small></div>`));
  const sources = currentSources();
  const section = (title, rows) => rows.length
    ? `<section class="sources"><h3>${title}</h3>${rows.join('')}</section>` : '';
  const group = (city) => sources.filter((s) => (s.campus === 'City') === city).map((s) => {
    const stamp = s.loading ? 'Checking…' : s.error && !s.updated ? 'Unavailable'
      : `${counts.get(s.name) || 0} mapped · ${s.error ? 'Cached ' : ''}${lastChecked(s.updated)}`;
    return `<div class="line"><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}${icon('external-link')}</a>
      <small class="${s.error ? 'warning' : ''}">${stamp}</small></div>`;
  });
  const selected = activeSchool();
  const scope = selected ? selected.name : region.school?.name || cityLabel(region);
  const updateText = data?.static
    ? 'Snapshot built ' + lastChecked(data.built) + '. Scheduled updates can run late.'
    : 'Checks every 10 minutes while open.';
  const range = sources.some((s) => s.campus === 'City')
    ? ` City events are within ${Math.round(miles(region.cityRadiusKm || 8))} miles of ${selected || region.school ? 'this campus' : 'a listed campus'}.` : '';
  return `<p><b>${esc(scope)}</b> · ${zoneAbbr}<br>${updateText}${range}</p>
    ${section(region.calendarId ? 'Nearby campus calendars' : 'Campus calendars', group(false))}
    ${section('City calendars', group(true))}
    ${region.id === 'new-york' ? section('Community meals for people in need', [
      '<div class="line"><a href="https://www.bowery.org/get-help/" target="_blank" rel="noopener noreferrer">The Bowery Mission</a><small>227 Bowery · Daily meals</small></div>',
      '<div class="line"><a href="https://www.freefoodharlem.org/" target="_blank" rel="noopener noreferrer">Free Food Harlem</a><small>39 W 119th St · Check holiday hours</small></div>',
    ]) : ''}
    ${region.id === 'pittsburgh' ? section('Food support · Check hours and eligibility', [
      '<div class="line"><a href="https://www.studentaffairs.pitt.edu/care-and-resources/pitt-pantry" target="_blank" rel="noopener noreferrer">Pitt Pantry</a><small>Pitt</small></div>',
      '<div class="line"><a href="https://www.cmu.edu/student-affairs/resources/cmu-pantry/" target="_blank" rel="noopener noreferrer">CMU Pantry</a><small>CMU students</small></div>',
      '<div class="line"><a href="https://www.fumcpittsburgh.org/missions" target="_blank" rel="noopener noreferrer">First Food &amp; Friends</a><small>Shadyside · Saturday lunch</small></div>',
      '<div class="line"><a href="https://steelcitytable.org/" target="_blank" rel="noopener noreferrer">Steel City Table</a><small>South Side · Tue and Thu dinner</small></div>',
    ]) : ''}
    ${section('More from organizers', channels)}
    ${channels.length ? '<p>Social links open separately. EduEat doesn’t import Instagram posts.</p>' : ''}
    <p>Counts include upcoming sessions with public locations, before date and topic filters. Check the organizer’s page for entry, registration and food details.</p>`;
}
$('#status').onclick = () => {
  if (!region || region.directoryOnly) return;
  panel('Public calendars', sourcePanel(), 'source-panel');
};

// A new city owns its own request. Late responses from a previous city cannot
// overwrite its calendar, map, indicators, or refresh timer.
async function update(manual = false) {
  if (!region || region.directoryOnly || pending) return;
  const request = new AbortController();
  pending = request;
  clearTimeout(due);
  $('#reload').classList.add('loading');
  let next = 60000;
  const timeout = setTimeout(() => request.abort(), 18000);
  try {
    const feed = region.calendarId || region.id;
    const response = await fetch(`data/${feed}.json` + (manual ? '?refresh=true' : ''), {
      cache: 'no-store', signal: request.signal,
    });
    if (!response.ok) throw new Error('Calendar failed');
    const fresh = await response.json();
    if (request !== pending) return;
    if (fresh.region !== feed || !Array.isArray(fresh.events) || !Array.isArray(fresh.sources)) {
      throw new Error('Calendar does not match the selected city');
    }
    if (region.calendarId) {
      fresh.events = fresh.events.filter((e) => km(region.center, lngLat(e)) <= 8);
    }
    if (fresh.static) {
      fresh.built = Date.parse(fresh.now);
      if (!Number.isFinite(fresh.built) || fresh.built < data?.built) {
        throw new Error('Invalid or older calendar snapshot');
      }
    }
    const old = data;
    data = fresh;
    offline = false;
    if (data.static) {
      const now = new Date();
      data.now = now.toISOString();
      data.today = dateKey(now);
      // GitHub can run the scheduled refresh hours late, so a late snapshot stays on the map
      // and the status line calls it delayed. The build already drops a calendar that has
      // failed for a day. A snapshot over three days old means the refresh has stopped.
      const expired = new Set();
      for (const source of data.sources) {
        if (now - data.built > SNAPSHOT_LIMIT ||
            (source.error && !(now - Date.parse(source.updated) <= 86400000))) {
          source.updated = null;
          source.error = true;
          expired.add(source.name);
        }
      }
      data.events = data.events.filter((e) =>
        !expired.has(e.source) && Date.parse(e.end || e.start) > now);
      next = 300000;
    }
    const loading = data.sources.some((s) => s.loading);
    const failed = data.sources.some((s) => s.error);
    showSync(currentSources());
    if ($('#panel.source-panel[open]')) $('#contents').innerHTML = sourcePanel();
    $('#reload').classList.toggle('loading', loading);
    if (manual && !loading) toast(currentSources().some((s) => s.error) ? 'Some calendars are unavailable. Open the source list for details.'
      : data.static ? 'Latest published calendar loaded.' : 'Calendars checked within the last minute.');
    if (loading) next = 1800;
    if (!old || JSON.stringify(old.events) !== JSON.stringify(data.events) || old.today !== data.today ||
        state.date === 'now' || old.sources.some((s) => s.loading) ||
        old.sources.some((s) => s.error) !== failed) {
      render(!chosen && (!old || (!old.events.length && data.events.length) || (old.sources.some((s) => s.loading) && !loading)));
    }
  } catch (error) {
    if (request !== pending) return;
    offline = true;
    $('#sync').textContent = data ? 'Offline · cached' : 'Offline';
    $('#status').classList.add('warn');
    $('#reload').classList.remove('loading');
    if (!data) {
      $('#count').textContent = 'No connection';
      $('#feed').innerHTML = '<div class="empty"><b>Calendars unavailable</b>Campus areas are still on the map.<span class="row"><button data-retry>Try again</button></span></div>';
    } else if (manual) toast('Could not refresh calendars.');
    console.warn('Calendar refresh failed', error);
  } finally {
    clearTimeout(timeout);
    if (request === pending) {
      pending = null;
      due = setTimeout(() => { if (!document.hidden) update(); }, next);
    }
  }
}
const zoomFor = (r) => (r.radius <= 4 ? 15 : r.radius <= 12 ? 13 : r.radius <= 25 ? 12 : 10);
const cityLabel = (r) => `${r.name}, ${r.state}`;
function setRegion(id, place = 'all', goal = 'all', nearby = false) {
  const next = regions.find((r) => r.id === id);
  if (!next) return;
  const alias = normalizePlace(place || '');
  place = next.schools.find((name) => normalizePlace(name) === alias)
    || (next.cityRadiusKm && ['city', 'nearby'].includes(alias) ? 'City' : 'all');
  try {
    localStorage.setItem('edu-region', id);
  } catch {}
  enterArea(next, place, goal, nearby);
}
function openSchool(id, goal = 'all', place = 'all') {
  const school = directory.byId.get(id);
  if (!school) return;
  const connected = directory.live.get(id);
  if (connected) return setRegion(connected.region.id, connected.label, goal);
  const near = directory.nearby(school, km);
  enterArea({
    id: 'school-' + id, name: school.city, state: school.state, center: school.center, radius: 2,
    directoryOnly: !near, school, schools: [school.name], campuses: { [school.name]: id },
    calendarId: near?.id, timezone: near?.timezone, cityRadiusKm: near?.cityRadiusKm,
  }, near?.cityRadiusKm && place === 'City' ? 'City' : 'all', near ? goal : 'all');
}
function enterArea(next, place, goal, nearby = false) {
  const changed = region?.id !== next.id;
  region = next;
  if ($('#panel').open) $('#panel').close();
  $('#quickPick').hidden = true;
  map.closePopup();
  if (changed) {
    clearTimeout(due);
    pending?.abort();
    pending = null;
    data = null;
    offline = false;
    chosen = null;
    results = [];
    pins.clearLayers();
    $('#count').textContent = 'Finding events…';
    $('#sync').textContent = 'Connecting';
    $('#status').classList.remove('warn');
    $('#feed').innerHTML = '';
  }
  Object.assign(state, {
    includeCity: !!(nearby && region.cityRadiusKm && region.schools.includes(place)),
    place, date: 'all', saved: false, q: '', food: goal === 'free' ? 'free' : 'all',
    interest: goal in topics ? goal : 'all',
  });
  $('#eventSearch').value = '';
  document.body.classList.toggle('guide', !!region.directoryOnly);
  if (mobile()) setLayout('');
  $('#cityName').textContent = cityLabel(region);
  document.title = `EduEat · ${region.school ? region.school.name : 'Free food & events in ' + region.name}`;
  initTime();
  writeSelection();
  render();
  $('#campus .active')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (changed || !data) update();
}

function guideHTML() {
  const s = region.school;
  const close = nearest(s.center);
  const search = new URL('https://www.google.com/search');
  search.searchParams.set('q', (s.host ? 'site:' + s.host.replace(/^www\./, '') : s.name) + ' campus events calendar');
  const nearby = [...directory.byId.values()].filter((v) => v.id !== s.id)
    .map((item) => ({ item, distance: km(item.center, s.center) }))
    .filter((row) => row.distance <= 80)
    .sort((a, b) => a.distance - b.distance).slice(0, 6);
  return `<div class="guide-body">
      <div class="guide-title">${icon('graduation-cap')}<h3>${esc(s.name)}</h3></div>
      <p>${esc(s.city)}, ${esc(s.state)} ${esc(s.zip)}</p>
      <div class="guide-links">
        ${s.host ? `<a href="https://${esc(s.host)}/" target="_blank" rel="noopener noreferrer">School website ${icon('external-link')}</a>` : ''}
        <a href="https://www.google.com/maps/dir/?api=1&amp;destination=${s.center.join(',')}" target="_blank" rel="noopener noreferrer">Directions ${icon('navigation')}</a>
      </div>
      <p>EduEat doesn’t have a calendar for this school yet. You can look for events on the school’s website.</p>
      <a class="cta" href="${esc(search.href)}" target="_blank" rel="noopener noreferrer">Search for campus events ${icon('arrow-up-right')}</a>
      ${close && close.d < 120 ? `<button class="nearby-events" data-region="${close.r.id}">See events in ${esc(close.r.name)} · ${distanceLabel(close.d)} ${icon('chevron-right')}</button>` : ''}
      ${nearby.length ? '<h3>Nearby schools</h3>' : ''}
      ${nearby.map(({item, distance}) => `<button class="pick" data-school="${item.id}">
          <b>${esc(item.name)}</b><small>${esc(item.city)}, ${esc(item.state)}</small>
          <span>${distanceLabel(distance)}</span></button>`).join('')}
      <small class="credit">Campus locations from <a href="https://nces.ed.gov/ipeds/" target="_blank" rel="noopener noreferrer">NCES IPEDS</a>. Distances are straight-line estimates.</small>
    </div>`;
}
function renderGuide(recenter) {
  $('#count').textContent = 'Campus guide';
  $('#feed').innerHTML = guideHTML();
  if (recenter) {
    $('#feed').scrollTop = 0;
    fit();
  }
}

function entryHTML({ item, city }) {
  const active = city ? item.id === region?.id : item.id === (region?.school?.id ?? region?.campuses[state.place]);
  const linked = city ? null : directory.live.get(item.id);
  const title = city ? cityLabel(item) : item.name;
  const subtitle = city ? item.schools.slice(0, 3).join(' · ') + (item.schools.length > 3 ? ` +${item.schools.length - 3}` : '') + (item.cityRadiusKm ? ' · City events' : '')
    : `${item.city}, ${item.state}${linked && !title.includes(linked.label) ? ' · ' + linked.label : ''}`;
  const n = city ? item.count : linked?.region.counts?.[linked.label];
  const badge = city || linked ? n == null ? 'Calendar' : `${n} event${n === 1 ? '' : 's'}` : directory.nearby(item, km) ? 'Nearby' : 'Map only';
  return `<button class="pick${active ? ' current' : ''}" data-${city ? 'region' : 'school'}="${esc(item.id)}">
      <b>${esc(title)}</b><small>${esc(subtitle)}</small>
      <span class="${city || linked ? 'has-calendar' : ''}">${badge}${icon('chevron-right')}</span>
    </button>`;
}
function pickEntry(button, goal = 'all') {
  if (button.dataset.region) setRegion(button.dataset.region, 'all', goal);
  if (button.dataset.school) openSchool(Number(button.dataset.school), goal);
}
function updateSuggestions() {
  const q = $('#eventSearch').value.trim();
  const node = $('#quickPick');
  const rows = q.length >= 2 && directory ? directory.search(q, 4).filter((entry) => entry.score >= 48) : [];
  node.hidden = !rows.length;
  node.dataset.exact = String(!!rows.length && rows[0].score >= 100);
  if (!rows.length) return;
  node.innerHTML = `<div class="list-heading">Cities & schools</div>${rows.map(entryHTML).join('')}
    <button class="see-all">Search all US campuses ${icon('chevron-right')}</button>`;
}
$('#eventSearch').oninput = (e) => {
  state.q = e.target.value.trim().toLowerCase();
  if (mobile() && document.body.classList.contains('full')) setLayout('list');
  if (!region?.directoryOnly) render();
  updateSuggestions();
};
$('#eventSearch').onfocus = updateSuggestions;
$('#quickPick').onclick = (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.classList.contains('see-all')) return welcome($('#eventSearch').value);
  pickEntry(b);
};
document.addEventListener('pointerdown', (e) => {
  if (!e.target.closest('#searchBox')) $('#quickPick').hidden = true;
});
$('#searchBox').addEventListener('focusout', (e) => {
  if (e.relatedTarget && !$('#searchBox').contains(e.relatedTarget)) $('#quickPick').hidden = true;
});
$('#searchBox').onkeydown = (e) => {
  const options = $$('#quickPick button');
  if (e.key === 'Enter' && e.target.id === 'eventSearch') {
    if (region?.directoryOnly || !results.length || $('#quickPick').dataset.exact === 'true') {
      if (!$('#quickPick').hidden && options[0]) options[0].click();
      else welcome(e.target.value);
    } else $('#quickPick').hidden = true;
    return;
  }
  if ($('#quickPick').hidden || !['ArrowUp', 'ArrowDown'].includes(e.key)) return;
  e.preventDefault();
  const index = options.indexOf(e.target) + (e.key === 'ArrowDown' ? 1 : -1);
  (options[index] || $('#eventSearch')).focus();
};
document.addEventListener('keydown', (e) => {
  if (e.key === '/' && !$('#panel').open && e.target.tagName !== 'INPUT') {
    e.preventDefault();
    $('#eventSearch').focus();
  }
  if (e.key === 'Escape' && !$('#panel').open) {
    if (!$('#quickPick').hidden) {
      e.preventDefault();
      $('#quickPick').hidden = true;
    } else map.closePopup();
  }
});

// Keep geolocation opt-in. Manual lookup works without any change to browser permissions.
function welcome(query = '') {
  const first = !region;
  let goal = 'all';
  panel(first ? 'Find your campus' : 'Choose a city or school', `
    <section class="picker-intro">
      <div class="intro-art" aria-hidden="true"></div>
      <div class="intro-body">
        <h3>${first ? 'Find your campus' : 'Change location'}</h3>
        <p class="lead">Find free food, talks and meetups near your school.</p>
        <button class="cta" id="useLocation">${icon('locate-fixed')}Use my location</button>
        ${first ? `<div class="goal"><b>I’m looking for</b><div class="row" id="goal">
          <button data-goal="all" class="active" aria-pressed="true">Anything</button>
          <button data-goal="free" aria-pressed="false">${icon('utensils')}Free food</button>
          <button data-goal="Networking" aria-pressed="false">Networking</button>
          <button data-goal="Career" aria-pressed="false">Career</button>
        </div></div>` : ''}
        <small class="credit">${directory.byId.size ? directory.byId.size.toLocaleString('en-US') + ' colleges across 50 states and DC. ' : ''}Campus maps use <a href="https://nces.ed.gov/ipeds/" target="_blank" rel="noopener noreferrer">NCES</a> and <a href="https://tigerweb.geo.census.gov/" target="_blank" rel="noopener noreferrer">US Census</a> data.</small>
      </div>
    </section>
    <section class="picker-results">
      <form id="where"><label>Search US campuses<span class="field">${icon('search')}<input type="search" id="whereInput" placeholder="City, school, ZIP or address" autocomplete="off" enterkeyhint="search"></span></label></form>
      <p id="whereNote" class="note" role="status"></p>
      <div class="list-heading" id="listHeading"></div>
      <div id="cityList" aria-label="Cities and schools"></div>
      <small class="credit">Calendar coverage varies by school. Unmatched searches are sent to <a href="https://nominatim.openstreetmap.org/" target="_blank" rel="noopener noreferrer">OpenStreetMap Nominatim</a> only when you submit.</small>
    </section>`, 'picker');
  const input = $('#whereInput');
  const note = $('#whereNote');
  const say = (message) => { note.textContent = message; };
  function search() {
    const q = input.value.trim();
    const rows = directory.search(q);
    $('#listHeading').textContent = q ? 'Matching cities & schools' : 'Cities with event calendars';
    $('#cityList').innerHTML = rows.length ? rows.map(entryHTML).join('') :
      '<div class="no-place">No local match. Try another school or press enter to look up a US address.</div>';
    $('#cityList').scrollTop = 0;
    say('');
  }
  const land = (p, what) => {
    const close = nearest(p);
    if (close && covers(close.r, p)) return setRegion(close.r.id, 'all', goal);
    note.innerHTML = `The closest event calendar to ${esc(what)} is <button class="link" data-region="${close.r.id}">${esc(cityLabel(close.r))}</button>, ${Math.round(miles(close.d))} mi away. You can also search by school.`;
  };
  $('#contents').onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.goal) {
      goal = b.dataset.goal;
      $$('#goal button').forEach((x) => {
        x.classList.toggle('active', x === b);
        x.setAttribute('aria-pressed', x === b);
      });
    } else pickEntry(b, goal);
  };
  $('#useLocation').onclick = async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    say('Finding you…');
    try {
      const p = await whereAmI();
      if (!b.isConnected || !$('#panel').open) return;
      showMe(p);
      land(p, 'your area');
    } catch (message) {
      say(message);
    } finally {
      b.disabled = false;
    }
  };
  input.value = query;
  input.oninput = search;
  search();
  $('#where').onsubmit = async (e) => {
    e.preventDefault();
    const q = input.value.trim();
    if (!q) return;
    const hit = $('#cityList .pick');
    if (hit) return pickEntry(hit, goal);
    if (note.textContent === 'Searching…') return;
    say('Searching…');
    try {
      const response = await fetch(
        'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&countrycodes=us&q=' + encodeURIComponent(q),
        { signal: AbortSignal.timeout(9000) },
      );
      const [place] = await response.json();
      if (!input.isConnected || !$('#panel').open || q !== input.value.trim()) return;
      if (!place) return say('No US place found. Try a city or school.');
      land([Number(place.lat), Number(place.lon)], place.name || q);
    } catch {
      say('Address search is unavailable. Try a city or school.');
    }
  };
  if (!first && !mobile()) input.focus();
}

$('#city').onclick = () => (regions.length ? welcome() : boot());
$('#panel').addEventListener('close', () => {
  if (!region && regions.length) setRegion(regions[0].id);
});
async function loadJSON(path) {
  const response = await fetch(path, { cache: 'no-cache', signal: AbortSignal.timeout(18000) });
  if (!response.ok) throw new Error(`${path} unavailable`);
  return response.json();
}

async function boot() {
  const [cities, catalog] = await Promise.allSettled([loadJSON('data/regions.json'), loadJSON('schools.json')]);
  if (cities.status === 'rejected' || !cities.value.length) {
    $('#count').textContent = 'No connection';
    $('#feed').innerHTML = '<div class="empty"><b>Unable to load cities</b>Check your connection and reload.<span class="row"><button data-boot>Try again</button></span></div>';
    $('[data-boot]').onclick = boot;
    return;
  }
  regions = cities.value;
  directory = new CampusDirectory(regions, catalog.status === 'fulfilled' ? catalog.value : []);
  loadJSON('areas.json').then((areas) => {
    campusLayer.setAreas(areas);
    if (region) {
      drawSchools();
      if (!chosen) fit();
    }
  }).catch(() => toast('Campus outlines unavailable. Showing school locations.'));
  if (catalog.status === 'rejected') toast('The campus directory is offline. City calendars are still available.');
  const params = new URLSearchParams(location.search);
  let last = null;
  try {
    last = localStorage.getItem('edu-region');
  } catch {}
  const goal = params.get('food') === 'free' ? 'free' : 'all';
  const school = Number(params.get('school'));
  if (directory.byId.has(school)) return openSchool(school, goal, params.get('campus'));
  const requested = regions.find((r) => r.id === params.get('city'));
  const known = requested || regions.find((r) => r.id === last);
  if (known) setRegion(known.id, requested ? params.get('campus') : 'all', goal, requested && params.get('nearby') === '1');
  else welcome();
}
$('#reload').onclick = () => (region ? update(true) : boot());
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) update();
});
window.addEventListener('resize', () => {
  map.invalidateSize();
  campusLayer.positionLabels();
});
boot();
