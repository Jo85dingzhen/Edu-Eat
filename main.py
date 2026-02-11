from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import uuid
import re

app = FastAPI()

# Sample Event Model
class Event(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    location_name: Optional[str] = None
    start_time: Optional[str] = None
    has_free_food: bool = False
    food_tier: Optional[str] = None
    food_items: List[str] = []
    tags: List[str] = []
    embedding: Optional[List[float]] = None

# Sample data
sample_events = [
    Event(id=str(uuid.uuid4()), title="PhD Defense: AI Research", description="Join us for a discussion on AI. Lunch will be provided.", location_name="Sennott Square", start_time="2026-01-22T12:00:00", has_free_food=True, food_tier="Full Meal", food_items=["Sandwiches", "Cookies"], tags=["Public Open", "Grad Students Only"]),
    Event(id=str(uuid.uuid4()), title="Club Party: Free Pizza Night", description="Come enjoy free pizza and drinks!", location_name="The Clubhouse", start_time="2026-01-22T18:00:00", has_free_food=True, food_tier="Full Meal", food_items=["Pizza", "Soda"], tags=["Public Open"]),
    Event(id=str(uuid.uuid4()), title="Coffee & Bagels", description="Grab a coffee and bagel before class!", location_name="Student Center", start_time="2026-01-22T09:00:00", has_free_food=True, food_tier="Light Snack", food_items=["Bagels", "Coffee"], tags=["Vegetarian"]),
    Event(id=str(uuid.uuid4()), title="Networking Event", description="Meet industry professionals. Snacks provided.", location_name="Career Services", start_time="2026-01-22T15:00:00", has_free_food=True, food_tier="Light Snack", food_items=["Cookies"], tags=["Public Open"]),
    Event(id=str(uuid.uuid4()), title="PhD Defense: Quantum Computing", description="Discuss the future of quantum computing. Dinner included.", location_name="Engineering Hall", start_time="2026-01-22T17:00:00", has_free_food=True, food_tier="Full Meal", food_items=["Dinner"], tags=["Grad Students Only"]),
]

# Mock AI Parser
def parse_event(description: str):
    food_tier = None
    tags = []

    if re.search(r"Lunch|Dinner|Sandwiches|Pizza", description, re.IGNORECASE):
        food_tier = "Full Meal"
    elif re.search(r"Cookies|Bagels|Coffee", description, re.IGNORECASE):
        food_tier = "Light Snack"

    if "Vegetarian" in description:
        tags.append("Vegetarian")
    if "Vegan" in description:
        tags.append("Vegan")
    if "Gluten-Free" in description:
        tags.append("Gluten-Free")
    if "Grad Students Only" in description:
        tags.append("Grad Students Only")
    else:
        tags.append("Public Open")

    return food_tier, tags

@app.get("/events", response_model=List[Event])
async def get_events(food_tier: Optional[str] = None):
    if food_tier:
        return [event for event in sample_events if event.food_tier == food_tier]
    return sample_events

@app.post("/analyze")
async def analyze_event(description: str):
    food_tier, tags = parse_event(description)
    return {"food_tier": food_tier, "tags": tags}
