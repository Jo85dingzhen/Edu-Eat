import 'package:flutter/foundation.dart';
import '../models/event.dart';
import '../services/api_service.dart';

class EventsProvider with ChangeNotifier {
  List<Event> _events = [];
  bool _isLoading = false;
  String? _error;
  String? _selectedFoodTier;
  List<Event> _filteredEvents = [];

  // Getters
  List<Event> get events => _filteredEvents.isEmpty ? _events : _filteredEvents;
  bool get isLoading => _isLoading;
  String? get error => _error;
  String? get selectedFoodTier => _selectedFoodTier;

  // Fetch all events
  Future<void> fetchEvents() async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _events = await ApiService.getEvents();
      _filteredEvents = [];
      _error = null;
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  // Filter events by food tier
  void filterByFoodTier(String? foodTier) {
    _selectedFoodTier = foodTier;
    
    if (foodTier == null) {
      _filteredEvents = [];
    } else {
      _filteredEvents = _events
          .where((event) => event.foodTier == foodTier)
          .toList();
    }
    
    notifyListeners();
  }

  // Filter events by tag
  void filterByTag(String tag) {
    _filteredEvents = _events
        .where((event) => event.tags.contains(tag))
        .toList();
    notifyListeners();
  }

  // Search events
  void searchEvents(String query) {
    if (query.isEmpty) {
      _filteredEvents = [];
    } else {
      _filteredEvents = _events
          .where((event) =>
              event.title.toLowerCase().contains(query.toLowerCase()) ||
              event.description?.toLowerCase().contains(query.toLowerCase()) ?? false)
          .toList();
    }
    notifyListeners();
  }

  // Get upcoming events (next 7 days)
  List<Event> getUpcomingEvents() {
    final now = DateTime.now();
    final weekFromNow = now.add(const Duration(days: 7));
    
    return _events
        .where((event) => 
            event.startTime != null &&
            event.startTime!.isAfter(now) &&
            event.startTime!.isBefore(weekFromNow))
        .toList();
  }

  // Get events with free food
  List<Event> getFreeFoodEvents() {
    return _events.where((event) => event.hasFreeFocd).toList();
  }

  // Get events by location
  List<Event> getEventsByLocation(String location) {
    return _events
        .where((event) => event.locationName?.contains(location) ?? false)
        .toList();
  }

  // Reset filters
  void resetFilters() {
    _filteredEvents = [];
    _selectedFoodTier = null;
    _error = null;
    notifyListeners();
  }

  // Clear error
  void clearError() {
    _error = null;
    notifyListeners();
  }
}
