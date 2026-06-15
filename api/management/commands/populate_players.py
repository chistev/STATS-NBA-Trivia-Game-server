from django.core.management.base import BaseCommand
from api.models import Player
from decimal import Decimal

class Command(BaseCommand):
    help = 'Populate the database with NBA player data'
    
    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting player data population...'))
        
        # Player data from your original players.js
        players_data = [
            {
                "name": "LeBron James",
                "position": "Forward",
                "team": "Los Angeles Lakers",
                "height": "6'9\"",
                "points_per_game": 27.1,
                "rebounds_per_game": 7.5,
                "assists_per_game": 7.4,
                "field_goal_percentage": "49.5%",
                "clue_1": "Averaged over 25 PPG in his career",
                "clue_2": "4x NBA Champion",
                "clue_3": "All-time leading scorer",
                "clue_4": "Played for Cleveland, Miami, LA"
            },
            {
                "name": "Stephen Curry",
                "position": "Guard",
                "team": "Golden State Warriors",
                "height": "6'2\"",
                "points_per_game": 24.8,
                "rebounds_per_game": 4.7,
                "assists_per_game": 6.4,
                "field_goal_percentage": "47.3%",
                "clue_1": "Greatest 3-point shooter of all time",
                "clue_2": "2x MVP (unanimous once)",
                "clue_3": "4x NBA Champion",
                "clue_4": "Leads NBA in career 3PM"
            },
            {
                "name": "Nikola Jokic",
                "position": "Center",
                "team": "Denver Nuggets",
                "height": "6'11\"",
                "points_per_game": 24.5,
                "rebounds_per_game": 12.5,
                "assists_per_game": 9.0,
                "field_goal_percentage": "55.5%",
                "clue_1": "Back-to-back-to-back MVP candidate",
                "clue_2": "2023 NBA Champion",
                "clue_3": "Elite passer for a big man",
                "clue_4": "Triple-double machine"
            },
            {
                "name": "Giannis Antetokounmpo",
                "position": "Forward",
                "team": "Milwaukee Bucks",
                "height": "6'11\"",
                "points_per_game": 28.5,
                "rebounds_per_game": 12.8,
                "assists_per_game": 5.9,
                "field_goal_percentage": "55.0%",
                "clue_1": "Greek Freak",
                "clue_2": "2021 NBA Champion",
                "clue_3": "MVP + DPOY winner",
                "clue_4": "Explosive athleticism"
            },
            {
                "name": "Jayson Tatum",
                "position": "Forward",
                "team": "Boston Celtics",
                "height": "6'8\"",
                "points_per_game": 26.9,
                "rebounds_per_game": 8.1,
                "assists_per_game": 4.6,
                "field_goal_percentage": "47.1%",
                "clue_1": "2024 NBA Champion",
                "clue_2": "All-NBA First Team",
                "clue_3": "Scoring leader for Celtics",
                "clue_4": "Elite playoff performer"
            },
            {
                "name": "Kevin Durant",
                "position": "Forward",
                "team": "Phoenix Suns",
                "height": "6'11\"",
                "points_per_game": 27.3,
                "rebounds_per_game": 7.0,
                "assists_per_game": 4.4,
                "field_goal_percentage": "50.2%",
                "clue_1": "Slim Reaper",
                "clue_2": "2x NBA Champion",
                "clue_3": "Scoring champion multiple times",
                "clue_4": "One of the greatest scorers ever"
            },
            {
                "name": "Luka Doncic",
                "position": "Guard",
                "team": "Dallas Mavericks",
                "height": "6'7\"",
                "points_per_game": 28.5,
                "rebounds_per_game": 8.5,
                "assists_per_game": 8.2,
                "field_goal_percentage": "48.0%",
                "clue_1": "Baby Face Assassin",
                "clue_2": "Triple-double threat",
                "clue_3": "MVP candidate every year",
                "clue_4": "Led Mavericks to Finals"
            },
            {
                "name": "Joel Embiid",
                "position": "Center",
                "team": "Philadelphia 76ers",
                "height": "7'0\"",
                "points_per_game": 30.5,
                "rebounds_per_game": 11.0,
                "assists_per_game": 4.2,
                "field_goal_percentage": "54.0%",
                "clue_1": "The Process",
                "clue_2": "2023 MVP",
                "clue_3": "Dominant post presence",
                "clue_4": "Scoring title winner"
            }
        ]
        
        # Clear existing data
        Player.objects.all().delete()
        self.stdout.write(self.style.WARNING('Cleared existing player data'))
        
        # Populate new data
        created_count = 0
        for player_data in players_data:
            player, created = Player.objects.get_or_create(
                name=player_data["name"],
                defaults={
                    "position": player_data["position"],
                    "team": player_data["team"],
                    "height": player_data["height"],
                    "points_per_game": Decimal(str(player_data["points_per_game"])),
                    "rebounds_per_game": Decimal(str(player_data["rebounds_per_game"])),
                    "assists_per_game": Decimal(str(player_data["assists_per_game"])),
                    "field_goal_percentage": player_data["field_goal_percentage"],
                    "clue_1": player_data["clue_1"],
                    "clue_2": player_data["clue_2"],
                    "clue_3": player_data["clue_3"],
                    "clue_4": player_data.get("clue_4", "")
                }
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'  Created: {player.name}'))
            else:
                self.stdout.write(f'  Updated: {player.name}')
        
        self.stdout.write(self.style.SUCCESS(f'\nSuccessfully populated database with {created_count} players'))
        self.stdout.write(self.style.SUCCESS(f'Total players in database: {Player.objects.count()}'))