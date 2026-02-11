class Event {
  final String id;
  final String title;
  final String? description;
  final String? locationName;
  final DateTime? startTime;
  final bool hasFreeFocd;
  final String? foodTier;
  final List<String> foodItems;
  final List<String> tags;

  Event({
    required this.id,
    required this.title,
    this.description,
    this.locationName,
    this.startTime,
    this.hasFreeFocd = false,
    this.foodTier,
    this.foodItems = const [],
    this.tags = const [],
  });

  // Factory constructor for JSON deserialization
  factory Event.fromJson(Map<String, dynamic> json) {
    return Event(
      id: json['id'] as String? ?? '',
      title: json['title'] as String? ?? '',
      description: json['description'] as String?,
      locationName: json['location_name'] as String?,
      startTime: json['start_time'] != null 
          ? DateTime.parse(json['start_time'] as String)
          : null,
      hasFreeFocd: json['has_free_food'] as bool? ?? false,
      foodTier: json['food_tier'] as String?,
      foodItems: List<String>.from(json['food_items'] as List? ?? []),
      tags: List<String>.from(json['tags'] as List? ?? []),
    );
  }

  // Convert to JSON
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'title': title,
      'description': description,
      'location_name': locationName,
      'start_time': startTime?.toIso8601String(),
      'has_free_food': hasFreeFocd,
      'food_tier': foodTier,
      'food_items': foodItems,
      'tags': tags,
    };
  }

  // Utility methods
  String get displayTitle {
    // If food_tier is Full Meal, extract first food item
    if (foodTier == 'Full Meal' && foodItems.isNotEmpty) {
      return '${_getFoodEmoji(foodItems.first)} ${foodItems.first}';
    } else if (foodTier == 'Light Snack' && foodItems.isNotEmpty) {
      return '${_getFoodEmoji(foodItems.first)} ${foodItems.first}';
    }
    return title;
  }

  String _getFoodEmoji(String foodItem) {
    final emojiMap = {
      'Pizza': '🍕',
      'Tacos': '🌮',
      'Sandwiches': '🥪',
      'Pasta': '🍝',
      'Salad': '🥗',
      'Bagels': '🥯',
      'Cookies': '🍪',
      'Donuts': '🍩',
      'Coffee': '☕',
      'Soda': '🥤',
      'Juice': '🧃',
      'Water': '💧',
      'Energy Drink': '⚡',
    };
    return emojiMap[foodItem] ?? '🍽️';
  }

  String get distanceDisplay => '0.2 mi'; // TODO: Implement actual distance calculation
}
