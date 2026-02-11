import 'package:flutter/material.dart';
import '../models/event.dart';
import '../theme/app_theme.dart';

class EventCard extends StatelessWidget {
  final Event event;
  final VoidCallback? onTap;

  const EventCard({
    Key? key,
    required this.event,
    this.onTap,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Header: Emoji + Food Item Name
              _buildHeader(context),
              
              const SizedBox(height: 12),
              
              // Sub-header: Location & Distance
              _buildSubheader(context),
              
              const SizedBox(height: 12),
              
              // Tag Rail (Horizontal Scroll)
              _buildTagRail(context),
              
              const SizedBox(height: 12),
              
              // Footer: Academic Title in Gray
              _buildFooter(context),
            ],
          ),
        ),
      ),
    );
  }

  /// Header: Large Emoji + Food Item Name
  Widget _buildHeader(BuildContext context) {
    final foodItemName = event.foodItems.isNotEmpty 
        ? event.foodItems.first 
        : 'Event';
    
    final foodEmoji = _getFoodEmoji(foodItemName);

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Text(
          foodEmoji,
          style: const TextStyle(fontSize: 40),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '$foodItemName & More',
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                  fontWeight: FontWeight.bold,
                  color: AppTheme.primaryOrange,
                ),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 4),
              // Food Tier Badge
              if (event.foodTier != null)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: AppTheme.primaryOrangeLight.withOpacity(0.2),
                    borderRadius: BorderRadius.circular(6),
                  ),
                  child: Text(
                    event.foodTier!,
                    style: Theme.of(context).textTheme.labelSmall?.copyWith(
                      color: AppTheme.primaryOrange,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }

  /// Sub-header: Location & Distance
  Widget _buildSubheader(BuildContext context) {
    return Row(
      children: [
        Icon(
          Icons.location_on_outlined,
          size: 16,
          color: AppTheme.mediumGray,
        ),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            '${event.locationName ?? "Unknown Location"} • ${event.distanceDisplay}',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
              color: AppTheme.mediumGray,
            ),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ),
      ],
    );
  }

  /// Tag Rail (Horizontal Scroll)
  Widget _buildTagRail(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: event.tags.map((tag) {
          return Padding(
            padding: const EdgeInsets.only(right: 8),
            child: _buildTagChip(context, tag),
          );
        }).toList(),
      ),
    );
  }

  /// Individual Tag Chip with Color Coding
  Widget _buildTagChip(BuildContext context, String tag) {
    final color = _getTagColor(tag);
    
    return Chip(
      label: Text(tag),
      backgroundColor: color.withOpacity(0.15),
      labelStyle: TextStyle(
        color: color,
        fontWeight: FontWeight.w600,
        fontSize: 12,
      ),
      side: BorderSide(color: color, width: 1),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(20),
      ),
    );
  }

  /// Footer: Academic Title in Gray
  Widget _buildFooter(BuildContext context) {
    return Text(
      event.title,
      style: Theme.of(context).textTheme.bodySmall?.copyWith(
        color: AppTheme.mediumGray,
        fontStyle: FontStyle.italic,
      ),
      maxLines: 2,
      overflow: TextOverflow.ellipsis,
    );
  }

  /// Get Food Emoji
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

  /// Get Tag Color Based on Type
  Color _getTagColor(String tag) {
    // Dietary Tags (Green)
    if (['Vegetarian', 'Vegan', 'Gluten-Free', 'Nut-Free'].contains(tag)) {
      return AppTheme.dietTagColor;
    }
    
    // Access/Restriction Tags (Red)
    if (['PhD Students Only', 'Faculty & Staff Only'].contains(tag)) {
      return AppTheme.restrictionTagColor;
    }
    
    // Access Tags (Blue)
    if (['Public Open'].contains(tag)) {
      return AppTheme.accessTagColor;
    }
    
    // Event Type Tags (Purple)
    if (['Academic Event', 'Student Organization', 'Competition'].contains(tag)) {
      return AppTheme.eventTypeTagColor;
    }
    
    // Default
    return AppTheme.primaryOrange;
  }
}
