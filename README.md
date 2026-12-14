# EduEat · Free food & campus events map

**Live site: <https://jo85dingzhen.github.io/Edu-Eat/>**

Find free food on and near campus, and the club meetings, talks and campus events that come with it, on a map covering 98 college towns and cities in all 50 states and DC. Start from your location or search a place, filter by what you are after, save an event and open the original listing. On macOS, launch **Open-EduEat.command**. See [map setup and sources](MAP.md) for other platforms and data coverage.

## Original CampusFeeds mobile prototype

A full-stack MVP application that helps students at UPitt and CMU find free food and academic events on campus.

## 🎯 Project Overview

**CampusFeeds** is designed with a "Hunger-Driven Design" philosophy to make it easy for students to discover:
- 🍕 Free food events
- 📚 Academic seminars and talks
- 🎉 Student organization activities
- 🏆 Competitions and hackathons

## 🏗️ Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.9+)
- **Database**: PostgreSQL
- **API**: RESTful with JSON responses
- **AI Parsing**: Simulated LLM using regex and keyword matching

### Frontend
- **Framework**: Flutter (Dart)
- **State Management**: Provider
- **Design**: Material Design 3 with custom "Hunger-Driven" theme
- **Primary Color**: Orange (#FF5722)

## 📁 Project Structure

```
Edu Eat/
├── backend/
│   ├── main.py              # FastAPI application with mock AI parser
│   ├── schema.sql           # PostgreSQL database schema
│   └── requirements.txt     # Python dependencies
│
├── frontend/
│   ├── lib/
│   │   ├── main.dart                    # App entry point
│   │   ├── models/
│   │   │   └── event.dart              # Event data model
│   │   ├── services/
│   │   │   └── api_service.dart        # HTTP client for backend API
│   │   ├── providers/
│   │   │   └── events_provider.dart    # State management (Provider)
│   │   ├── theme/
│   │   │   └── app_theme.dart          # App theming and colors
│   │   ├── screens/
│   │   │   └── home_screen.dart        # Main feed screen
│   │   └── widgets/
│   │       └── event_card.dart         # Reusable event card component
│   ├── pubspec.yaml                    # Flutter dependencies
│   └── android/ios/                    # Platform-specific code
│
└── README.md                           # This file
```

## 🚀 Getting Started

### Backend Setup

1. **Install Python dependencies**:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Set up PostgreSQL database**:
   ```bash
   # Create database
   createdb campusfeeds
   
   # Run schema
   psql campusfeeds < schema.sql
   ```

3. **Start FastAPI server**:
   ```bash
   python main.py
   ```
   Server will run on `http://localhost:8000`

4. **Test the API**:
   - Visit http://localhost:8000/docs for interactive Swagger UI
   - Visit http://localhost:8000/health for health check

### Frontend Setup

1. **Install Flutter** (if not already installed):
   ```bash
   flutter pub global activate fvm
   fvm install 3.16.0
   ```

2. **Install dependencies**:
   ```bash
   cd frontend
   flutter pub get
   ```

3. **Run the app**:
   ```bash
   flutter run
   ```

## 📊 Database Schema

The `events` table stores information about university events with free food:

```sql
CREATE TABLE events (
  id UUID PRIMARY KEY,
  title TEXT NOT NULL,
  description TEXT,
  location_name TEXT,
  start_time TIMESTAMP,
  
  -- Food Classification
  has_free_food BOOLEAN,
  food_tier TEXT,              -- 'Full Meal', 'Light Snack', 'Beverage Only'
  food_items TEXT[],           -- e.g., ['Pizza', 'Salad']
  
  -- Tags and Access
  tags TEXT[],                 -- e.g., ['Vegetarian', 'Public Open']
  
  -- Embedding for recommendations
  embedding vector(1536)
);
```

## 🧠 Mock AI Parser Logic

The backend includes a simulated LLM parser that extracts event information from text descriptions:

### Food Tier Detection
- **Full Meal**: Pizza, Sandwiches, Tacos, Pasta, Lunch, Dinner
- **Light Snack**: Cookies, Bagels, Donuts, Muffins
- **Beverage Only**: Coffee, Tea, Juice, Soda

### Tag Classification
- **Dietary**: Vegetarian, Vegan, Gluten-Free, Nut-Free
- **Access**: Public Open, PhD Students Only, Faculty & Staff Only
- **Event Type**: Academic Event, Student Organization, Competition

Example:
```
Input: "Free pizza for all grad students at the ML seminar. Vegetarian options available."
Output:
{
  "has_free_food": true,
  "food_tier": "Full Meal",
  "food_items": ["Pizza"],
  "tags": ["Vegetarian", "PhD Students Only", "Academic Event"]
}
```

## 🎨 Frontend Design Philosophy

### "Hunger-Driven Design"
- **Primary Color**: Orange (#FF5722) for appetite stimulation
- **Typography**: Bold, clear headings
- **Layout**: Food-first design with large food emojis

### Event Card Component
The main UI component displays:
1. **Header**: Large Emoji + Food Item Name (e.g., "🍕 Pizza & Wings")
2. **Sub-header**: Location & Distance
3. **Tag Rail**: Horizontal scrollable tags with color coding:
   - Green: Dietary restrictions
   - Red: Access restrictions
   - Blue: Public/Open access
   - Purple: Event types
4. **Footer**: Academic title in small gray text

## 🔌 API Endpoints

### Events
- `GET /events` - Get all events with optional filters
- `GET /events/{event_id}` - Get a specific event
- `GET /events/filter/by-tag?tag=...` - Filter by tag

### Analysis
- `POST /analyze` - Analyze raw event text and extract structure

### Utility
- `GET /health` - Health check
- `GET /stats` - Event statistics

## 💾 Sample Data

The backend includes 5 sample events:
1. Computer Vision Seminar - PhD event with pizza
2. ACM Club Social Mixer - All students, full meal
3. Faculty & Staff Coffee Hour - Light snacks
4. Machine Learning Hackathon - Competition with full meal
5. Economics Club Meeting - Light snacks

## 🚧 Future Enhancements

- [ ] Real LLM integration (GPT-4, Claude, etc.)
- [ ] Vector embeddings for event recommendations
- [ ] Location-based filtering with maps
- [ ] User authentication and preferences
- [ ] Event notifications
- [ ] Social features (bookmarks, sharing)
- [ ] Admin dashboard for event creation
- [ ] Real-time event updates

## 📝 Notes

- The current implementation uses mock data for demonstration
- The frontend connects to `http://localhost:8000` by default
- For production, use environment variables for API URLs
- The regex-based parser is sufficient for MVP; upgrade to real LLM for production

## 👥 Contributors

Built with ❤️ for students who love free food!

## 📄 License

MIT License - Feel free to use and modify for your campus!
