import 'package:http/http.dart' as http;
import 'dart:convert';
import '../models/event.dart';

class ApiService {
  static const String baseUrl = 'http://localhost:8000';
  
  // Fetch all events
  static Future<List<Event>> getEvents({
    String? foodTier,
    bool? hasFreeFocd,
    bool sortByTime = true,
  }) async {
    try {
      final Uri url = Uri.parse('$baseUrl/events').replace(
        queryParameters: {
          if (foodTier != null) 'food_tier': foodTier,
          if (hasFreeFocd != null) 'has_free_food': hasFreeFocd.toString(),
          'sort_by_time': sortByTime.toString(),
        },
      );

      final response = await http.get(url);

      if (response.statusCode == 200) {
        final List<dynamic> jsonData = json.decode(response.body);
        return jsonData.map((data) => Event.fromJson(data as Map<String, dynamic>)).toList();
      } else {
        throw Exception('Failed to load events: ${response.statusCode}');
      }
    } catch (e) {
      throw Exception('Error fetching events: $e');
    }
  }

  // Fetch single event
  static Future<Event> getEventById(String eventId) async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/events/$eventId'),
      );

      if (response.statusCode == 200) {
        return Event.fromJson(json.decode(response.body) as Map<String, dynamic>);
      } else {
        throw Exception('Failed to load event');
      }
    } catch (e) {
      throw Exception('Error fetching event: $e');
    }
  }

  // Analyze event description
  static Future<Map<String, dynamic>> analyzeEvent(String description) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/analyze'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({'description': description}),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body) as Map<String, dynamic>;
      } else {
        throw Exception('Failed to analyze event');
      }
    } catch (e) {
      throw Exception('Error analyzing event: $e');
    }
  }

  // Filter events by tag
  static Future<Map<String, dynamic>> filterEventsByTag(String tag) async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/events/filter/by-tag').replace(
          queryParameters: {'tag': tag},
        ),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body) as Map<String, dynamic>;
      } else {
        throw Exception('Failed to filter events');
      }
    } catch (e) {
      throw Exception('Error filtering events: $e');
    }
  }

  // Get statistics
  static Future<Map<String, dynamic>> getStats() async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/stats'),
      );

      if (response.statusCode == 200) {
        return json.decode(response.body) as Map<String, dynamic>;
      } else {
        throw Exception('Failed to load stats');
      }
    } catch (e) {
      throw Exception('Error fetching stats: $e');
    }
  }

  // Health check
  static Future<bool> healthCheck() async {
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/health'),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }
}
