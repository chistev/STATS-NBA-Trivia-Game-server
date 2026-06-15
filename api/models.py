from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal

class User(AbstractUser):
    """Custom user model with game statistics"""
    total_games_played = models.IntegerField(default=0)
    total_wins = models.IntegerField(default=0)
    total_score = models.IntegerField(default=0)
    best_streak = models.IntegerField(default=0)
    current_streak = models.IntegerField(default=0)
    total_clues_revealed = models.IntegerField(default=0)
    avg_guesses_per_win = models.FloatField(default=0)
    
    # For tracking daily play
    last_play_date = models.DateField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'auth_user'  # Use the default auth_user table
        indexes = [
            models.Index(fields=['username']),
            models.Index(fields=['total_score']),
            models.Index(fields=['total_wins']),
        ]
    
    @property
    def win_rate(self):
        if self.total_games_played == 0:
            return 0
        return round((self.total_wins / self.total_games_played) * 100, 1)
    
    @property
    def average_score(self):
        if self.total_games_played == 0:
            return 0
        return round(self.total_score / self.total_games_played, 1)
    
    def update_streak(self, won):
        """Update streak based on game result"""
        from django.utils import timezone
        today = timezone.now().date()
        
        if won:
            if self.last_play_date == today - timezone.timedelta(days=1):
                self.current_streak += 1
            elif self.last_play_date != today:
                self.current_streak = 1
            else:
                # Already played today, don't change streak
                pass
            
            if self.current_streak > self.best_streak:
                self.best_streak = self.current_streak
        else:
            self.current_streak = 0
        
        self.last_play_date = today
        self.save()


class Player(models.Model):
    POSITION_CHOICES = [
        ('Guard', 'Guard'),
        ('Forward', 'Forward'),
        ('Center', 'Center'),
        ('Guard-Forward', 'Guard-Forward'),
        ('Forward-Center', 'Forward-Center'),
    ]
    
    name = models.CharField(max_length=100, unique=True, db_index=True)
    position = models.CharField(max_length=50, choices=POSITION_CHOICES)
    team = models.CharField(max_length=100)
    height = models.CharField(max_length=10)
    points_per_game = models.DecimalField(max_digits=4, decimal_places=1, validators=[MinValueValidator(0)])
    rebounds_per_game = models.DecimalField(max_digits=4, decimal_places=1, validators=[MinValueValidator(0)])
    assists_per_game = models.DecimalField(max_digits=4, decimal_places=1, validators=[MinValueValidator(0)])
    field_goal_percentage = models.CharField(max_length=10)
    
    clue_1 = models.CharField(max_length=200)
    clue_2 = models.CharField(max_length=200)
    clue_3 = models.CharField(max_length=200)
    clue_4 = models.CharField(max_length=200, blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['team']),
            models.Index(fields=['position']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.team})"
    
    def get_clues(self):
        clues = [self.clue_1, self.clue_2, self.clue_3]
        if self.clue_4:
            clues.append(self.clue_4)
        return clues
    
    def get_stats(self):
        return {
            'points': float(self.points_per_game),
            'rebounds': float(self.rebounds_per_game),
            'assists': float(self.assists_per_game),
            'fg': self.field_goal_percentage
        }
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'position': self.position,
            'team': self.team,
            'height': self.height,
            'clues': self.get_clues(),
            'stats': self.get_stats()
        }


class GameSession(models.Model):
    """Track individual game sessions for users"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='game_sessions', null=True, blank=True)
    session_id = models.CharField(max_length=100, db_index=True)
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    date = models.DateField(auto_now_add=True, db_index=True)
    won = models.BooleanField(default=False)
    guesses_count = models.IntegerField(default=0)
    clues_revealed_count = models.IntegerField(default=0)
    score = models.IntegerField(default=0)
    time_taken_seconds = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['session_id', 'date']),
            models.Index(fields=['user', 'date']),
            models.Index(fields=['score']),
        ]
    
    def __str__(self):
        user_str = self.user.username if self.user else f"Anonymous-{self.session_id[:8]}"
        return f"{user_str} - {self.date} - {'Won' if self.won else 'Lost'}"


class LeaderboardEntry(models.Model):
    """Pre-computed leaderboard entries for performance"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='leaderboard_entries')
    period = models.CharField(max_length=20, choices=[
        ('all_time', 'All Time'),
        ('monthly', 'Monthly'),
        ('weekly', 'Weekly'),
    ], db_index=True)
    rank = models.IntegerField()
    score = models.IntegerField()
    win_rate = models.FloatField()
    games_played = models.IntegerField()
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['user', 'period']
        indexes = [
            models.Index(fields=['period', 'rank']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.period} - Rank {self.rank}"


class GlobalStats(models.Model):
    """Track global game statistics"""
    date = models.DateField(unique=True, db_index=True)
    total_plays = models.IntegerField(default=0)
    total_wins = models.IntegerField(default=0)
    total_unique_users = models.IntegerField(default=0)
    total_anonymous_plays = models.IntegerField(default=0)
    average_score = models.FloatField(default=0)
    average_guesses = models.FloatField(default=0)
    
    # Percentile data for different metrics
    score_percentiles = models.JSONField(default=dict)
    guesses_percentiles = models.JSONField(default=dict)
    
    class Meta:
        ordering = ['-date']
        verbose_name_plural = "Global stats"
    
    def __str__(self):
        return f"Stats for {self.date}"