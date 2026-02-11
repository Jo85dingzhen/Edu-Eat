import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/events_provider.dart';
import '../theme/app_theme.dart';
import '../widgets/event_card.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({Key? key}) : super(key: key);

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late EventsProvider _eventsProvider;
  final TextEditingController _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _eventsProvider = Provider.of<EventsProvider>(context, listen: false);
    // Fetch events on initialization
    _eventsProvider.fetchEvents();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: _buildAppBar(context),
      body: Consumer<EventsProvider>(
        builder: (context, provider, child) {
          if (provider.isLoading) {
            return const Center(
              child: CircularProgressIndicator(
                color: AppTheme.primaryOrange,
              ),
            );
          }

          if (provider.error != null) {
            return _buildErrorWidget(context, provider);
          }

          if (provider.events.isEmpty) {
            return _buildEmptyWidget(context);
          }

          return _buildEventsList(context, provider);
        },
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () {
          _eventsProvider.fetchEvents();
        },
        backgroundColor: AppTheme.primaryOrange,
        child: const Icon(Icons.refresh),
      ),
    );
  }

  /// Build AppBar with Search
  PreferredSizeWidget _buildAppBar(BuildContext context) {
    return AppBar(
      title: const Text(
        'CampusFeeds',
        style: TextStyle(
          fontSize: 24,
          fontWeight: FontWeight.bold,
          fontFamily: 'Poppins',
        ),
      ),
      elevation: 2,
    );
  }

  /// Build Events List
  Widget _buildEventsList(BuildContext context, EventsProvider provider) {
    return CustomScrollView(
      slivers: [
        // Search Bar
        SliverToBoxAdapter(
          child: _buildSearchBar(context, provider),
        ),

        // Filter Chips
        SliverToBoxAdapter(
          child: _buildFilterChips(context, provider),
        ),

        // Events List
        SliverList(
          delegate: SliverChildBuilderDelegate(
            (context, index) {
              final event = provider.events[index];
              return EventCard(
                event: event,
                onTap: () {
                  // TODO: Navigate to event detail screen
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text('Opened: ${event.title}'),
                      duration: const Duration(seconds: 2),
                    ),
                  );
                },
              );
            },
            childCount: provider.events.length,
          ),
        ),

        // Bottom padding
        const SliverToBoxAdapter(
          child: SizedBox(height: 80),
        ),
      ],
    );
  }

  /// Build Search Bar
  Widget _buildSearchBar(BuildContext context, EventsProvider provider) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: TextField(
        controller: _searchController,
        onChanged: (value) {
          if (value.isEmpty) {
            provider.resetFilters();
          } else {
            provider.searchEvents(value);
          }
        },
        decoration: InputDecoration(
          hintText: 'Search events...',
          prefixIcon: const Icon(
            Icons.search,
            color: AppTheme.mediumGray,
          ),
          suffixIcon: _searchController.text.isNotEmpty
              ? IconButton(
                  icon: const Icon(Icons.clear),
                  onPressed: () {
                    _searchController.clear();
                    provider.resetFilters();
                  },
                )
              : null,
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: const BorderSide(
              color: AppTheme.lightGray,
            ),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: const BorderSide(
              color: AppTheme.lightGray,
            ),
          ),
        ),
      ),
    );
  }

  /// Build Filter Chips
  Widget _buildFilterChips(BuildContext context, EventsProvider provider) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        child: Row(
          children: [
            // Full Meal Filter
            FilterChip(
              label: const Text('🍕 Full Meal'),
              selected: provider.selectedFoodTier == 'Full Meal',
              onSelected: (selected) {
                if (selected) {
                  provider.filterByFoodTier('Full Meal');
                } else {
                  provider.filterByFoodTier(null);
                }
              },
              backgroundColor: Colors.white,
              selectedColor: AppTheme.primaryOrange.withOpacity(0.2),
              side: BorderSide(
                color: provider.selectedFoodTier == 'Full Meal'
                    ? AppTheme.primaryOrange
                    : AppTheme.lightGray,
              ),
            ),
            const SizedBox(width: 8),

            // Light Snack Filter
            FilterChip(
              label: const Text('🍪 Light Snack'),
              selected: provider.selectedFoodTier == 'Light Snack',
              onSelected: (selected) {
                if (selected) {
                  provider.filterByFoodTier('Light Snack');
                } else {
                  provider.filterByFoodTier(null);
                }
              },
              backgroundColor: Colors.white,
              selectedColor: AppTheme.primaryOrange.withOpacity(0.2),
              side: BorderSide(
                color: provider.selectedFoodTier == 'Light Snack'
                    ? AppTheme.primaryOrange
                    : AppTheme.lightGray,
              ),
            ),
            const SizedBox(width: 8),

            // Beverage Filter
            FilterChip(
              label: const Text('🥤 Beverage'),
              selected: provider.selectedFoodTier == 'Beverage Only',
              onSelected: (selected) {
                if (selected) {
                  provider.filterByFoodTier('Beverage Only');
                } else {
                  provider.filterByFoodTier(null);
                }
              },
              backgroundColor: Colors.white,
              selectedColor: AppTheme.primaryOrange.withOpacity(0.2),
              side: BorderSide(
                color: provider.selectedFoodTier == 'Beverage Only'
                    ? AppTheme.primaryOrange
                    : AppTheme.lightGray,
              ),
            ),
            const SizedBox(width: 8),

            // Reset Filter
            if (provider.selectedFoodTier != null)
              FilterChip(
                label: const Text('Clear'),
                onSelected: (selected) {
                  provider.filterByFoodTier(null);
                },
                backgroundColor: AppTheme.accentRed.withOpacity(0.2),
                side: const BorderSide(color: AppTheme.accentRed),
              ),
          ],
        ),
      ),
    );
  }

  /// Build Error Widget
  Widget _buildErrorWidget(BuildContext context, EventsProvider provider) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Icon(
            Icons.error_outline,
            color: AppTheme.accentRed,
            size: 64,
          ),
          const SizedBox(height: 16),
          Text(
            'Oops! Something went wrong',
            style: Theme.of(context).textTheme.headlineSmall,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 32),
            child: Text(
              provider.error ?? 'Unknown error',
              style: Theme.of(context).textTheme.bodyMedium,
              textAlign: TextAlign.center,
            ),
          ),
          const SizedBox(height: 24),
          ElevatedButton(
            onPressed: () {
              provider.clearError();
              provider.fetchEvents();
            },
            child: const Text('Try Again'),
          ),
        ],
      ),
    );
  }

  /// Build Empty Widget
  Widget _buildEmptyWidget(BuildContext context) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Icon(
            Icons.inbox_outlined,
            color: AppTheme.lightGray,
            size: 64,
          ),
          const SizedBox(height: 16),
          Text(
            'No Events Found',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          Text(
            'Try adjusting your filters or search',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ],
      ),
    );
  }
}
