# CampusFeeds - Quick Start

> The live Pittsburgh event map is at <https://jo85dingzhen.github.io/Edu-Eat/>. See [MAP.md](MAP.md). This guide covers the original FastAPI + Flutter prototype.

## 🎯 Project status

✅ **Backend**
- FastAPI app (`backend/main.py`)
- PostgreSQL schema (`backend/schema.sql`)
- Mock AI event parser
- 6 REST API endpoints
- 5 sample events

✅ **Frontend**
- Flutter app shell (`frontend/lib/main.dart`)
- Custom "Hunger-Driven" theme
- EventCard component (core UI)
- Home screen (HomeScreen)
- Event state Provider
- API client
- Search and filtering

✅ **Configuration**
- Project metadata (`project.json`)
- Environment example (`backend/.env.example`)
- Documentation (`README.md`)

---

## 🚀 Run the backend

### Step 1: Install dependencies
```bash
cd backend
pip install -r requirements.txt
```

### Step 2: Set up the database
```bash
# Create the database
createdb campusfeeds

# Load the schema
psql campusfeeds < schema.sql
```

### Step 3: Start the server
```bash
python main.py
```

**Result:** the server runs at http://localhost:8000

**Try the API:** open http://localhost:8000/docs

---

## 📱 Run the frontend

### Step 1: Get packages
```bash
cd frontend
flutter pub get
```

### Step 2: Run the app
```bash
flutter run
```

**Platforms:** Android, iOS, Web, Windows, macOS

---

## 📋 API endpoints

| Method | Endpoint | Purpose |
|------|------|------|
| GET | `/events` | List all events |
| GET | `/events/{id}` | Get one event |
| GET | `/events/filter/by-tag` | Filter by tag |
| POST | `/analyze` | Analyze event text |
| GET | `/health` | Health check |
| GET | `/stats` | Statistics |

---

## 🧪 Examples

### Test the mock AI parser
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Free pizza for all grad students at the ML seminar. Vegetarian options available."
  }'
```

**Response:**
```json
{
  "has_free_food": true,
  "food_tier": "Full Meal",
  "food_items": ["Pizza"],
  "tags": ["Vegetarian", "PhD Students Only", "Academic Event"]
}
```

### List all events
```bash
curl http://localhost:8000/events
```

### Filter by food tier
```bash
curl "http://localhost:8000/events?food_tier=Full%20Meal"
```

---

## 🎨 UI components

### EventCard layout
```
┌─────────────────────────────────┐
│ 🍕 Pizza & More    [Full Meal]  │
│ Sennott Square • 0.2 mi         │
│ ┌──────────────────────────────┐│
│ │ Vegetarian | PhD Only | Acad ││
│ └──────────────────────────────┘│
│ Computer Vision Seminar         │
└─────────────────────────────────┘
```

### Tag colors
- 🟢 **Green** - dietary tags (Vegetarian, Vegan, Gluten-Free)
- 🔴 **Red** - restriction tags (PhD Students Only, Faculty Only)
- 🔵 **Blue** - open to the public (Public Open)
- 🟣 **Purple** - event type (Academic, Organization, Competition)

---

## 📊 Database views

### upcoming_free_food_events
Events with free food in the next 7 days

### events_by_food_tier
Event counts grouped by food tier

---

## 🔧 Configuration

### .env
Copy `backend/.env.example` to `backend/.env` and fill in your own values. Never commit `.env`.
```
DATABASE_URL=postgresql://user:password@localhost:5432/campusfeeds
API_HOST=0.0.0.0
API_PORT=8000
API_DEBUG=True
```

### project.json
Project metadata, tech stack and quick-start commands

---

## 📝 Mock AI parsing rules

### Food tier detection
- **Full Meal**: Pizza, Sandwiches, Tacos, Pasta, Lunch, Dinner
- **Light Snack**: Cookies, Bagels, Donuts, Muffins
- **Beverage Only**: Coffee, Tea, Juice, Soda

### Tag categories
- **Dietary**: Vegetarian, Vegan, Gluten-Free, Nut-Free
- **Access**: Public Open, PhD Students Only, Faculty & Staff Only
- **Event type**: Academic Event, Student Organization, Competition

---

## 🐛 Troubleshooting

**Q: The frontend can't reach the backend?**
- Make sure the backend is running at http://localhost:8000
- Check firewall settings
- Verify `baseUrl` in `lib/services/api_service.dart`

**Q: Database connection fails?**
- Make sure PostgreSQL is running
- Check the database name: `campusfeeds`
- Check the connection string and credentials

**Q: Flutter packages won't download?**
- Run `flutter clean`
- Run `flutter pub get` again
- Check your network connection

---

## 📚 Next steps

1. **Connect a real LLM API** (OpenAI, Anthropic, etc.)
2. **Add user authentication**
3. ~~**Add location services and a map**~~ Done: see [MAP.md](MAP.md)
4. **Add event notifications**
5. **Build an admin dashboard**

---

Enjoy CampusFeeds! 🎉🍕
