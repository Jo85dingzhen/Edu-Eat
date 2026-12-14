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
};
const format = (options) => new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', ...options });
const clock = format({ hour: 'numeric', minute: '2-digit' });
const date = format({ month: 'short', day: 'numeric', weekday: 'short' });
const shortDate = format({ month: 'short', day: 'numeric' });
const at = (s) => clock.format(new Date(s)).replace(':00 ', ' ');
const dayAfter = (key) => new Date(Date.parse(key + 'T12:00:00Z') + 86400000).toISOString().slice(0, 10);
const state = { place: 'all', food: 'all', date: 'all', category: 'all', q: '', saved: false };
let data,
  results = [],
  chosen,
  popup,
  userPoint,
  due,
  busy = false,
  toastTimer;
let saved = new Set();
try {
  saved = new Set(JSON.parse(localStorage.getItem('edu-saved-v1') || '[]'));
} catch {}
$$('[data-i]').forEach((i) => (i.outerHTML = icon(i.dataset.i)));
// The key starts open on wide screens and folded on phones, where space is tight.
$('#key').open = !mobile();

const map = L.map('map', {
  zoomControl: false,
  zoomSnap: 0.25,
  minZoom: 11,
  maxZoom: 19,
  attributionControl: true,
}).setView([40.4439, -79.9515], 15);
map.attributionControl.setPrefix(false);
// A quiet basemap: land, water, parks, main roads and their names. Small streets,
// shops, transit and place labels are dropped so the colored pins carry the page.
const KEEP = /^(background|park|water|landuse_residential|landcover_wood|building|highway_major_(casing|inner|subtle)|highway_motorway_(casing|inner|subtle)|highway-name-major)$/;
const ATTRIBUTION =
  '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> · © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>';
fetch('https://tiles.openfreemap.org/styles/positron')
  .then((r) => (r.ok ? r.json() : Promise.reject()))
  .then((style) => {
    style.layers = style.layers.filter((layer) => KEEP.test(layer.id));
    L.maplibreGL({ style, attribution: ATTRIBUTION, interactive: false }).addTo(map);
  })
  .catch(() => toast('Map tiles unavailable. Event details are still in the list.'));
const pins = L.layerGroup().addTo(map);
const lngLat = (e) => [e.lat, e.lng];
// One color per answer to “is there food?”. A grouped pin takes the best offer inside it.
const tones = ['free', 'provided', 'other'];
const foodTone = (e) => (e.food === 'Free food' ? 'free' : e.food ? 'provided' : 'other');
function toast(text) {
  clearTimeout(toastTimer);
  $('#toast').hidden = false;
  $('#toast').textContent = text;
  toastTimer = setTimeout(() => ($('#toast').hidden = true), 4200);
}
function fit() {
  const points = results.map(lngLat);
  if (!points.length) return map.setView([40.4439, -79.9515], 15, { animate: false });
  const slim = map.getSize().y < 370;
  // Keep pins clear of the open map key in the bottom-left corner.
  const key = $('#key');
  const side = key.open && key.offsetParent ? key.offsetWidth + 30 : 40;
  map.fitBounds(points, {
    paddingTopLeft: [side, slim ? 69 : 100],
    paddingBottomRight: [65, slim ? 23 : 66],
    maxZoom: 17,
    animate: false,
  });
}
function setLayout(mode) {
  document.body.className = mode;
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
  fit();
};
$('#plus').onclick = () => map.zoomIn();
$('#minus').onclick = () => map.zoomOut();
$('#locate').onclick = () => {
  if (!navigator.geolocation) return toast('Location is unavailable on this device.');
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      const p = [coords.latitude, coords.longitude];
      if (map.distance(p, [40.444, -79.951]) > 20000)
        return toast('You’re outside the Pittsburgh campus area.');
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
      map.setView(p, 16);
    },
    () => toast('Could not find your location. Check browser permissions.'),
    { timeout: 7000 },
  );
};
function saveButton(e) {
  const on = saved.has(e.id);
  return `<button class="save" data-save="${e.id}" aria-pressed="${on}" aria-label="${on ? 'Unsave' : 'Save'} ${esc(e.title)}">${icon('bookmark')}</button>`;
}
function when(e, detailed = false) {
  const day = e.start.slice(0, 10);
  const key =
    day === data.today ? 'Today' : day === dayAfter(data.today) ? 'Tomorrow' : date.format(new Date(e.start));
  const t = e.allDay
    ? 'All day'
    : at(e.start) +
      (detailed && e.end
        ? ' – ' + (e.end.slice(0, 10) !== day ? shortDate.format(new Date(e.end)) + ' ' : '') + at(e.end)
        : '');
  return `${detailed ? date.format(new Date(e.start)) : key} · ${t}${detailed && !e.allDay ? ' ET' : ''}`;
}
const typeIcon = (e) => (e.food ? 'utensils' : labels[e.category]);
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
  return `<span class="tags"><span class="tag ${e.food ? 'meal ' + foodTone(e) : e.category}">${e.food ? icon('utensils') : ''}${e.food || e.category}</span><span class="tag">${e.campus}</span></span>`;
}
const place = (e) => `<span class="place">${icon('map-pin')}<span>${esc(e.venue)}</span></span>`;
function card(e) {
  return `<article class="event ${chosen === e.id ? 'chosen' : ''}" id="e-${e.id}"><button class="open" data-show="${e.id}">${thumb(e)}
  <span class="copy"><span class="when">${when(e)}</span><span class="title">${esc(e.title)}</span>${place(e)}${tags(e)}</span></button>${saveButton(e)}</article>`;
}
function drawPins() {
  pins.clearLayers();
  const groups = [];
  for (const e of results) {
    const p = map.latLngToLayerPoint(lngLat(e));
    const group = groups.find((g) => g.point.distanceTo(p) < 43);
    if (group) group.rows.push(e);
    else groups.push({ point: p, rows: [e] });
  }
  for (const { rows } of groups) {
    const e = rows.find((item) => item.id === chosen) || rows[0];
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
        className: chosen === e.id ? 'selected' : 'marker',
        iconSize: [30, 30],
        iconAnchor: [15, 15],
        html: `<div class="pin ${tone}">${rows.length > 1 ? rows.length : ''}</div>`,
      }),
    }).addTo(pins);
    marker.getElement().setAttribute('aria-label', desc);
    marker.on('click', () => openEvent(e, rows));
  }
}
map.on('zoomend', drawPins);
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
      : `<strong>${e.campus} · ${e.category}</strong>`;
  const overview =
    e.summary || `${e.category} event at ${e.venue}. Check the listing for opening hours and access details.`;
  const snippet = overview.length > 155 ? overview.slice(0, 155).replace(/\s+\S*$/, '') + '…' : overview;
  const food = e.food
    ? `<p class="offer"><b>${esc(e.food)}.</b> ${esc(e.foodNote || '')} ${e.food === 'Food provided' ? 'Price not specified.' : ''}</p>`
    : '';
  return `<section class="pop">
    <div class="foot">${pages}${saveButton(e)}<button data-dismiss aria-label="Close event">${icon('x')}</button></div>
    <div class="pop-top">${thumb(e)}<div><h3 title="${esc(e.title)}">${esc(e.title)}</h3>${tags(e)}</div></div>
    <span class="stamp">${icon('clock-3')}${when(e, true)}</span>${place(e)}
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
  $('#saveCount').textContent = saved.size;
}
$('#feed').onclick = (e) => {
  const item = e.target.closest('button');
  if (!item) return;
  if (item.dataset.save) save(item.dataset.save);
  if (item.dataset.show) openEvent(results.find((x) => x.id === item.dataset.show));
  if (item.dataset.clear !== undefined) reset();
};
function matches(e) {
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
  if (state.place !== 'all' && state.place !== e.campus) return false;
  if (state.food === 'free' && e.food !== 'Free food') return false;
  if (state.food === 'provided' && !e.food) return false;
  if (state.category !== 'all' && state.category !== e.category) return false;
  return (
    !state.q ||
    [e.title, e.venue, e.summary, e.category, e.food, e.campus, e.source]
      .join(' ')
      .toLowerCase()
      .includes(state.q)
  );
}
function render(recenter = true) {
  if (recenter) map.closePopup();
  $('#saved').setAttribute('aria-pressed', state.saved);
  $('#saveCount').textContent = saved.size;
  $('h1').textContent = state.saved ? 'Saved events' : 'Explore events';
  for (const [key, attr] of [
    ['date', 'date'],
    ['place', 'place'],
    ['food', 'food'],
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
  $('#filters').classList.toggle('active', state.category !== 'all');
  if (!data) return;
  if (!data.sources.some((s) => s.loading || s.error)) {
    const upcoming = new Set(data.events.map((e) => e.id));
    saved = new Set([...saved].filter((id) => upcoming.has(id)));
    $('#saveCount').textContent = saved.size;
  }
  results = data.events
    .filter(matches)
    .sort((a, b) => Number(!!b.food) - Number(!!a.food) || Date.parse(a.start) - Date.parse(b.start));
  if (chosen && !results.some((r) => r.id === chosen)) map.closePopup();
  const loading = data.sources.some((s) => s.loading);
  $('#count').textContent =
    results.length + ' event' + (results.length === 1 ? '' : 's') + (state.date === 'now' ? ' now' : '');
  const unavailable = data.sources.every((s) => s.error && !s.updated);
  const none = loading
    ? 'Checking calendars…'
    : unavailable
      ? 'Calendars unavailable'
      : state.food === 'free'
        ? 'No confirmed free food'
        : state.saved
          ? 'No matching saved events'
          : 'No matching events';
  const msg = loading
    ? 'Looking for events with public locations.'
    : unavailable
      ? 'Try refreshing in a minute.'
      : state.food === 'free'
        ? 'Choose Food provided to include events that don’t list a price.'
        : state.saved
          ? 'Use the bookmark on an event to keep it here.'
          : 'Try a different date or area.';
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
  $('#feed').innerHTML = results.length
    ? visible.map(card).join('')
    : `<div class="empty"><b>${none}</b>${msg}${loading ? '' : '<button data-clear>Show all events</button>'}</div>`;
  if (recenter) {
    $('#feed').scrollTop = 0;
    fit();
  }
  drawPins();
}
function reset() {
  Object.assign(state, { place: 'all', food: 'all', date: 'all', category: 'all', q: '', saved: false });
  $('input[type=search]').value = '';
  render();
}
$$('[data-food],[data-date],[data-place]').forEach(
  (b) =>
    (b.onclick = () => {
      Object.assign(state, b.dataset);
      render();
      if (document.body.classList.contains('full') && !results.length)
        toast('No matches. Change the area or switch to List.');
    }),
);
$('#saved').onclick = () => {
  const savedOnly = !state.saved;
  reset();
  state.saved = savedOnly;
  if (mobile()) setLayout('list');
  render();
};
$('input[type=search]').oninput = (e) => {
  state.q = e.target.value.trim().toLowerCase();
  if (mobile() && document.body.className === 'full') setLayout('list');
  render();
};
document.addEventListener('keydown', (e) => {
  if (e.key === '/' && !$('dialog').open && e.target.tagName !== 'INPUT') {
    e.preventDefault();
    $('input[type=search]').focus();
  }
  if (e.key === 'Escape') map.closePopup();
});
function panel(title, body) {
  $('h2').textContent = title;
  $('#contents').innerHTML = body;
  $('dialog').showModal();
}
$('#close').onclick = () => $('dialog').close();
$('#choose').onclick = () => {
  if (!data) return toast('Connecting to calendars…');
  panel(
    'Choose a date',
    `<form><label>Pittsburgh time<input type="date" required min="${data.today}" max="${data.last}" value="${/^\d/.test(state.date) ? state.date : data.today}"></label><button class="cta">Show events</button></form>`,
  );
  $('form').onsubmit = (e) => {
    e.preventDefault();
    state.date = $('form input').value;
    $('dialog').close();
    render();
  };
};
$('#filters').onclick = () => {
  panel(
    'Filter events',
    `<form><label>Category<select id="category"><option value="all">All categories</option>${Object.keys(
      labels,
    )
      .map((k) => '<option>' + k + '</option>')
      .join(
        '',
      )}</select></label><p>“Free food” requires explicit wording. “Food provided” also includes offers with no stated price. Check registration and eligibility before heading out.</p><button class="cta">Apply filters</button></form>`,
  );
  $('#category').value = state.category;
  $('form').onsubmit = (e) => {
    e.preventDefault();
    state.category = $('#category').value;
    $('dialog').close();
    render();
  };
};
$('#status').onclick = () => {
  panel(
    'Public calendars',
    `<p>Times are local to Pittsburgh. Calendars are rechecked ${data?.static ? 'about every 30 minutes' : 'every 10 minutes while the map is open'}. Only public locations around Oakland are mapped. Repeated all-day events appear once in the list. Choose a date to see a specific session. A numbered pin groups events in the same area.</p>${(data?.sources || []).map((s) => `<div class="line"><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}${icon('external-link')}</a><small>${s.loading ? 'Checking…' : s.error ? (s.updated ? 'Cached' : 'Unavailable') : at(s.updated)}</small></div>`).join('')}<p>Events can require registration, payment or campus access. The organizer’s listing has the latest details.</p>`,
  );
};
async function update(manual = false) {
  if (busy) return;
  busy = true;
  clearTimeout(due);
  $('#reload').classList.add('loading');
  let next = 60000;
  try {
    const response = await fetch('calendar.json' + (manual ? '?refresh=true' : ''), {
      cache: 'no-store',
      signal: AbortSignal.timeout(12000),
    });
    if (!response.ok) throw new Error('Calendar failed');
    const old = data;
    data = await response.json();
    if (data.static) {
      // The hosted snapshot is rebuilt on a schedule, so the browser keeps the clock:
      // drop what has ended since the build and recompute “today” in Pittsburgh time.
      const now = new Date();
      data.now = now.toISOString();
      data.today = format({ year: 'numeric', month: '2-digit', day: '2-digit' })
        .formatToParts(now)
        .filter((p) => p.type !== 'literal')
        .sort((a, b) => 'ymd'.indexOf(a.type[0]) - 'ymd'.indexOf(b.type[0]))
        .map((p) => p.value)
        .join('-');
      data.events = data.events.filter((e) => Date.parse(e.end || e.start) > now);
    }
    const loading = data.sources.some((s) => s.loading);
    const failed = data.sources.some((s) => s.error);
    const dates = data.sources
      .map((s) => s.updated)
      .filter(Boolean)
      .sort();
    const stamp = dates.length ? at(dates.at(-1)) : '';
    $('#sync').textContent = loading ? 'Checking…' : failed ? 'Partial data' : 'Updated ' + stamp;
    $('#status').classList.toggle('warn', failed);
    $('#reload').classList.toggle('loading', loading);
    if (manual && !loading)
      toast(
        failed
          ? 'Some calendars are unavailable.'
          : data.static
            ? 'Showing the latest snapshot. Calendars are rechecked about every 30 minutes.'
            : 'Calendars checked within the last minute.',
      );
    if (loading) next = 1800;
    if (
      !old ||
      JSON.stringify(old.events) !== JSON.stringify(data.events) ||
      old.today !== data.today ||
      state.date === 'now' ||
      old.sources.some((s) => s.loading)
    ) {
      render(!chosen && (!old || old.sources.some((s) => s.loading)));
    }
  } catch {
    $('#sync').textContent = data ? 'Offline · cached' : 'Offline';
    $('#status').classList.add('warn');
    $('#reload').classList.remove('loading');
    if (!data) {
      $('#count').textContent = 'No connection';
      $('#feed').innerHTML = '<div class="empty">Unable to load calendars. Use refresh to try again.</div>';
    } else if (manual) toast('Could not refresh calendars.');
  } finally {
    busy = false;
    due = setTimeout(() => {
      if (!document.hidden) update();
    }, next);
  }
}
$('#reload').onclick = () => update(true);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) update();
});
window.addEventListener('resize', () => map.invalidateSize());
update();
