-- CampusFeeds Database Schema
-- PostgreSQL Schema for Events Table

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- Events Table
CREATE TABLE IF NOT EXISTS events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT NOT NULL,
  description TEXT,
  location_name TEXT,
  start_time TIMESTAMP,
  
  -- Food Classification
  has_free_food BOOLEAN DEFAULT FALSE,
  food_tier TEXT CHECK (food_tier IN ('Full Meal', 'Light Snack', 'Beverage Only')),
  food_items TEXT[] DEFAULT ARRAY[]::TEXT[],
  
  -- Access & Tags (Human Readable, No Abbreviations)
  tags TEXT[] DEFAULT ARRAY[]::TEXT[],
  
  -- Metadata
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  
  -- Vector for Recommendation (Placeholder)
  embedding vector(1536) DEFAULT NULL
);

-- Create indexes for better query performance
CREATE INDEX idx_events_start_time ON events (start_time);
CREATE INDEX idx_events_has_free_food ON events (has_free_food);
CREATE INDEX idx_events_food_tier ON events (food_tier);
CREATE INDEX idx_events_tags ON events USING GIN (tags);
CREATE INDEX idx_events_location ON events (location_name);

-- Create full-text search index
CREATE INDEX idx_events_fulltext ON events USING GIN (
  to_tsvector('english', title || ' ' || COALESCE(description, ''))
);

-- View for upcoming events with free food
CREATE OR REPLACE VIEW upcoming_free_food_events AS
SELECT 
  id,
  title,
  description,
  location_name,
  start_time,
  food_tier,
  food_items,
  tags
FROM events
WHERE has_free_food = TRUE 
  AND start_time > CURRENT_TIMESTAMP
ORDER BY start_time ASC;

-- View for events by food tier
CREATE OR REPLACE VIEW events_by_food_tier AS
SELECT 
  food_tier,
  COUNT(*) as event_count,
  ARRAY_AGG(id) as event_ids
FROM events
WHERE has_free_food = TRUE
GROUP BY food_tier;

-- Trigger function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_events_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = CURRENT_TIMESTAMP;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically update updated_at
DROP TRIGGER IF EXISTS events_update_timestamp ON events;
CREATE TRIGGER events_update_timestamp
BEFORE UPDATE ON events
FOR EACH ROW
EXECUTE FUNCTION update_events_updated_at();

-- Sample data insertion (optional, for testing)
INSERT INTO events (title, description, location_name, start_time, has_free_food, food_tier, food_items, tags) 
VALUES 
  (
    'Computer Vision Seminar',
    'PhD seminar on advanced computer vision techniques. Free pizza and vegetarian options provided.',
    'Sennott Square 2nd Floor',
    CURRENT_TIMESTAMP + INTERVAL '2 hours',
    TRUE,
    'Full Meal',
    ARRAY['Pizza', 'Pasta', 'Salad'],
    ARRAY['Vegetarian', 'PhD Students Only', 'Academic Event']
  ),
  (
    'ACM Club Social Mixer',
    'Casual hangout with free pizza, tacos, and beverages. All students welcome!',
    'Benedum Center Lobby',
    CURRENT_TIMESTAMP + INTERVAL '4 hours',
    TRUE,
    'Full Meal',
    ARRAY['Pizza', 'Tacos', 'Soda'],
    ARRAY['Public Open', 'Student Organization']
  ),
  (
    'Faculty & Staff Coffee Hour',
    'Complimentary coffee, bagels, and donuts. Faculty and staff only.',
    'Faculty Club',
    CURRENT_TIMESTAMP + INTERVAL '1 hour',
    TRUE,
    'Light Snack',
    ARRAY['Bagels', 'Coffee', 'Donuts'],
    ARRAY['Faculty & Staff Only']
  ),
  (
    'Machine Learning Hackathon',
    '48-hour hackathon with free meals throughout. Pizza, sandwiches, and energy drinks provided.',
    'Gates Center',
    CURRENT_TIMESTAMP + INTERVAL '1 day',
    TRUE,
    'Full Meal',
    ARRAY['Pizza', 'Sandwiches', 'Energy Drink'],
    ARRAY['Public Open', 'Competition', 'Vegetarian']
  ),
  (
    'Economics Club Weekly Meeting',
    'Weekly meeting discussing market trends. Light refreshments including cookies and beverages.',
    'Posvar Hall Room 501',
    CURRENT_TIMESTAMP + INTERVAL '3 hours',
    TRUE,
    'Light Snack',
    ARRAY['Cookies', 'Coffee', 'Juice'],
    ARRAY['Public Open', 'Student Organization']
  );
