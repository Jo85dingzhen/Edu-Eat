CREATE TABLE events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT NOT NULL,
  description TEXT,
  location_name TEXT,
  start_time TIMESTAMP,
  has_free_food BOOLEAN DEFAULT FALSE,
  food_tier TEXT,
  food_items TEXT[],
  tags TEXT[],
  embedding VECTOR(1536)
);