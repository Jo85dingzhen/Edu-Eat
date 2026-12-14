'use strict';

// The search index is public IPEDS data. No type-ahead text leaves the browser.
const normalizePlace = (value) => value.toLowerCase().normalize('NFKD')
  .replace(/[\u0300-\u036f.']/g, '').replace(/[^a-z0-9]+/g, ' ').trim();

const stateNames = {
  AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado',
  CT: 'Connecticut', DE: 'Delaware', DC: 'District of Columbia', FL: 'Florida', GA: 'Georgia',
  HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois', IN: 'Indiana', IA: 'Iowa', KS: 'Kansas', KY: 'Kentucky',
  LA: 'Louisiana', ME: 'Maine', MD: 'Maryland', MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota',
  MS: 'Mississippi', MO: 'Missouri', MT: 'Montana', NE: 'Nebraska', NV: 'Nevada', NH: 'New Hampshire',
  NJ: 'New Jersey', NM: 'New Mexico', NY: 'New York', NC: 'North Carolina', ND: 'North Dakota',
  OH: 'Ohio', OK: 'Oklahoma', OR: 'Oregon', PA: 'Pennsylvania', RI: 'Rhode Island',
  SC: 'South Carolina', SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah',
  VT: 'Vermont', VA: 'Virginia', WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming',
};
const cityAliases = {
  'new-york': 'NYC|New York City|Manhattan|Brooklyn',
  'bay-area': 'SF|Bay Area|San Francisco|Silicon Valley',
  'los-angeles': 'LA',
  'washington-dc': 'DC|Washington DC',
  pittsburgh: 'PGH',
  philadelphia: 'Philly',
  'st-louis': 'Saint Louis|STL',
  'san-diego': 'La Jolla',
  boston: 'Cambridge MA',
  minneapolis: 'Twin Cities',
};

class CampusDirectory {
  constructor(regions, schools) {
    this.neighbors = new Map();
    this.byId = new Map(schools.map((s) => [s.id, s]));
    this.live = new Map();
    this.entries = [];
    for (const region of regions) {
      for (const [label, id] of Object.entries(region.campuses)) this.live.set(id, { region, label });
      this.index(region, true, cityAliases[region.id] || '');
    }
    for (const s of schools) {
      const label = this.live.get(s.id)?.label || '';
      this.index(s, false, label + '|' + s.aliases);
    }
  }
  // Reuse a nearby public calendar without changing which school is highlighted
  // or attributing a neighboring school's listings to it.
  nearby(school, distance) {
    if (this.neighbors.has(school.id)) return this.neighbors.get(school.id);
    let closest = null;
    let best = 8;
    for (const [id, source] of this.live) {
      const other = this.byId.get(id);
      if (!other || Math.abs(school.center[0] - other.center[0]) > 0.08) continue;
      const d = distance(other.center, school.center);
      if (d <= best) {
        closest = source.region;
        best = d;
      }
    }
    this.neighbors.set(school.id, closest);
    return closest;
  }
  index(item, city, aliases) {
    const name = normalizePlace(item.name);
    const location = normalizePlace((item.city || item.name) + ' ' + item.state);
    const nicknames = aliases.split('|').filter(Boolean).map(normalizePlace);
    const text = [name, ...nicknames, location, stateNames[item.state].toLowerCase(), item.zip].join(' ');
    this.entries.push({ item, city, name, location, nicknames, text });
  }
  search(query, limit = 24) {
    const q = normalizePlace(query);
    if (!q) return this.entries.filter((r) => r.city);
    const words = q.split(' ');
    const matches = [];
    for (const entry of this.entries) {
      const { item, city, name, location, nicknames, text } = entry;
      if (!words.every((w) => text.includes(w))) continue;
      let score = 0;
      if (name === q || location === q || item.zip === q) score = 110;
      else if (nicknames.includes(q)) score = 100;
      else if (name.startsWith(q)) score = 76;
      else if (location.startsWith(q)) score = 68;
      else if (nicknames.some((n) => n.startsWith(q))) score = 62;
      else if (name.includes(' ' + q)) score = 56;
      else if (text.includes(' ' + q + ' ')) score = 48;
      else if (words.length > 1) score = 42;
      else if (q.length >= 3) score = 30;
      else continue;
      score += city ? 12 : this.live.has(item.id) ? 7 : 0;
      matches.push({ item, city, score: score + (item.size || 0) });
    }
    return matches.sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name)).slice(0, limit);
  }
}
