"""
CampusFeeds Backend - FastAPI Application
A hyper-local food & event finder for UPitt and CMU students
"""

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
import uuid
import re
from enum import Enum

if __package__:
    from .map_app import app as campus_map
else:
    from map_app import app as campus_map

app = FastAPI(title="CampusFeeds API", version="1.0.0")

app.mount("/map", campus_map)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== Data Models ====================

class FoodTier(str, Enum):
    FULL_MEAL = "Full Meal"
    LIGHT_SNACK = "Light Snack"
    BEVERAGE_ONLY = "Beverage Only"


class EventResponse(BaseModel):
    id: str
    title: str
    description: Optional[str]
    location_name: Optional[str]
    start_time: Optional[str]
    has_free_food: bool
    food_tier: Optional[FoodTier]
    food_items: List[str]
    tags: List[str]


class ParseRequest(BaseModel):
    description: str


class ParsedEvent(BaseModel):
    has_free_food: bool
    food_tier: Optional[FoodTier]
    food_items: List[str]
    tags: List[str]


# ==================== Mock AI Parser ====================

def parse_event(description: str) -> ParsedEvent:
    """
    Mock LLM-like parser that extracts food info and tags from event description.
    Uses keyword matching and regex to simulate intelligent parsing.
    """
    description_lower = description.lower()
    
    # Determine Food Tier
    food_tier = None
    food_items = []
    
    full_meal_keywords = ["lunch", "dinner", "sandwiches", "pizza", "tacos", "burgers", "pasta", "main course"]
    light_snack_keywords = ["cookies", "bagels", "coffee", "donuts", "muffins", "snacks", "refreshments"]
    beverage_keywords = ["drinks", "beverages", "soda", "juice", "tea", "water"]
    
    has_full_meal = any(keyword in description_lower for keyword in full_meal_keywords)
    has_light_snack = any(keyword in description_lower for keyword in light_snack_keywords)
    has_beverage = any(keyword in description_lower for keyword in beverage_keywords)
    
    if has_full_meal:
        food_tier = FoodTier.FULL_MEAL
        # Extract food items mentioned
        food_mentions = {
            "pizza": r"pizza",
            "tacos": r"tacos",
            "sandwiches": r"sandwich|sandwiches",
            "pasta": r"pasta",
            "salad": r"salad",
            "cookies": r"cookies",
            "bagels": r"bagels",
        }
        for item, pattern in food_mentions.items():
            if re.search(pattern, description_lower):
                food_items.append(item.title())
        if not food_items:
            food_items = ["Pizza", "Pasta", "Sandwiches"]
    elif has_light_snack:
        food_tier = FoodTier.LIGHT_SNACK
        food_items = ["Cookies", "Bagels", "Coffee", "Donuts"]
    elif has_beverage:
        food_tier = FoodTier.BEVERAGE_ONLY
        food_items = ["Soda", "Water", "Coffee", "Juice"]
    
    # Extract Tags
    tags = []
    
    # Diet Tags
    if "vegetarian" in description_lower:
        tags.append("Vegetarian")
    if "vegan" in description_lower:
        tags.append("Vegan")
    if "gluten" in description_lower or "gluten-free" in description_lower:
        tags.append("Gluten-Free")
    if "nut" in description_lower or "peanut" in description_lower or "allergy" in description_lower:
        tags.append("Nut-Free")
    
    # Access Tags
    if "phd" in description_lower or "graduate" in description_lower:
        tags.append("PhD Students Only")
    elif "faculty" in description_lower or "staff" in description_lower:
        tags.append("Faculty & Staff Only")
    else:
        tags.append("Public Open")
    
    # Event Type Tags
    if "seminar" in description_lower or "talk" in description_lower or "lecture" in description_lower:
        tags.append("Academic Event")
    if "club" in description_lower or "organization" in description_lower:
        tags.append("Student Organization")
    if "hackathon" in description_lower or "competition" in description_lower:
        tags.append("Competition")
    
    has_free_food = food_tier is not None
    
    return ParsedEvent(
        has_free_food=has_free_food,
        food_tier=food_tier,
        food_items=food_items,
        tags=tags if tags else ["Public Open"]
    )


# ==================== Sample Data ====================

SAMPLE_EVENTS = [
    {
        "id": str(uuid.uuid4()),
        "title": "Computer Vision Seminar",
        "description": "PhD seminar on advanced computer vision techniques. Free pizza and vegetarian options provided.",
        "location_name": "Sennott Square 2nd Floor",
        "start_time": (datetime.now() + timedelta(hours=2)).isoformat(),
        "has_free_food": True,
        "food_tier": "Full Meal",
        "food_items": ["Pizza", "Pasta", "Salad"],
        "tags": ["Vegetarian", "PhD Students Only", "Academic Event"]
    },
    {
        "id": str(uuid.uuid4()),
        "title": "ACM Club Social Mixer",
        "description": "Casual hangout with free pizza, tacos, and beverages. All students welcome!",
        "location_name": "Benedum Center Lobby",
        "start_time": (datetime.now() + timedelta(hours=4)).isoformat(),
        "has_free_food": True,
        "food_tier": "Full Meal",
        "food_items": ["Pizza", "Tacos", "Soda"],
        "tags": ["Public Open", "Student Organization"]
    },
    {
        "id": str(uuid.uuid4()),
        "title": "Faculty & Staff Coffee Hour",
        "description": "Complimentary coffee, bagels, and donuts. Faculty and staff only.",
        "location_name": "Faculty Club",
        "start_time": (datetime.now() + timedelta(hours=1)).isoformat(),
        "has_free_food": True,
        "food_tier": "Light Snack",
        "food_items": ["Bagels", "Coffee", "Donuts"],
        "tags": ["Faculty & Staff Only", "Light Snack"]
    },
    {
        "id": str(uuid.uuid4()),
        "title": "Machine Learning Hackathon",
        "description": "48-hour hackathon with free meals throughout. Pizza, sandwiches, and energy drinks provided.",
        "location_name": "Gates Center",
        "start_time": (datetime.now() + timedelta(days=1)).isoformat(),
        "has_free_food": True,
        "food_tier": "Full Meal",
        "food_items": ["Pizza", "Sandwiches", "Energy Drink"],
        "tags": ["Public Open", "Competition", "Vegetarian"]
    },
    {
        "id": str(uuid.uuid4()),
        "title": "Economics Club Weekly Meeting",
        "description": "Weekly meeting discussing market trends. Light refreshments including cookies and beverages.",
        "location_name": "Posvar Hall Room 501",
        "start_time": (datetime.now() + timedelta(hours=3)).isoformat(),
        "has_free_food": True,
        "food_tier": "Light Snack",
        "food_items": ["Cookies", "Coffee", "Juice"],
        "tags": ["Public Open", "Student Organization"]
    }
]


# ==================== API Endpoints ====================

@app.get("/")
def read_root():
    """Root endpoint - API status"""
    return {"status": "CampusFeeds API is running", "version": "1.0.0"}


@app.get("/events", response_model=List[EventResponse])
def get_events(
    food_tier: Optional[str] = Query(None, description="Filter by food tier"),
    has_free_food: Optional[bool] = Query(None, description="Filter by free food availability"),
    sort_by_time: bool = Query(True, description="Sort by start time")
):
    """
    Get all events with optional filtering.
    
    Query Parameters:
    - food_tier: "Full Meal", "Light Snack", or "Beverage Only"
    - has_free_food: true/false
    - sort_by_time: Sort by start_time (default: true)
    """
    events = SAMPLE_EVENTS.copy()
    
    # Apply filters
    if food_tier:
        events = [e for e in events if e.get("food_tier") == food_tier]
    
    if has_free_food is not None:
        events = [e for e in events if e.get("has_free_food") == has_free_food]
    
    # Sort by time
    if sort_by_time:
        events.sort(key=lambda e: e.get("start_time", ""))
    
    return events


@app.get("/events/{event_id}", response_model=EventResponse)
def get_event(event_id: str):
    """Get a specific event by ID"""
    for event in SAMPLE_EVENTS:
        if event["id"] == event_id:
            return event
    return {"error": "Event not found"}


@app.post("/analyze", response_model=ParsedEvent)
def analyze_event(request: ParseRequest):
    """
    Analyze raw event description text and extract structure.
    
    Accepts a description string and returns parsed event data:
    - has_free_food
    - food_tier
    - food_items
    - tags
    """
    parsed = parse_event(request.description)
    return parsed


@app.get("/events/filter/by-tag")
def filter_events_by_tag(tag: str = Query(..., description="Tag to filter by")):
    """
    Filter events by a specific tag.
    
    Example tags: "Vegetarian", "Public Open", "PhD Students Only", "Academic Event"
    """
    filtered = [
        e for e in SAMPLE_EVENTS 
        if tag in e.get("tags", [])
    ]
    return {
        "tag": tag,
        "count": len(filtered),
        "events": filtered
    }


@app.get("/stats")
def get_stats():
    """Get statistics about available events"""
    return {
        "total_events": len(SAMPLE_EVENTS),
        "events_with_free_food": sum(1 for e in SAMPLE_EVENTS if e.get("has_free_food")),
        "food_tiers": {
            "Full Meal": sum(1 for e in SAMPLE_EVENTS if e.get("food_tier") == "Full Meal"),
            "Light Snack": sum(1 for e in SAMPLE_EVENTS if e.get("food_tier") == "Light Snack"),
            "Beverage Only": sum(1 for e in SAMPLE_EVENTS if e.get("food_tier") == "Beverage Only"),
        },
        "common_tags": _get_common_tags()
    }


def _get_common_tags():
    """Helper function to get most common tags"""
    tag_counts = {}
    for event in SAMPLE_EVENTS:
        for tag in event.get("tags", []):
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    return sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)


# ==================== Health Check ====================

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
