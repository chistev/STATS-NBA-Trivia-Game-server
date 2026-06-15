from django.urls import path
from . import views

urlpatterns = [
    # Auth endpoints
    path('auth/register/', views.register, name='register'),
    path('auth/login/', views.login, name='login'),
    path('auth/logout/', views.logout, name='logout'),
    path('auth/profile/', views.get_profile, name='profile'),
    path('auth/stats/', views.get_user_stats, name='user-stats'),
    
    # Leaderboard and stats
    path('leaderboard/', views.get_leaderboard, name='leaderboard'),
    path('leaderboard/<str:period>/', views.get_leaderboard, name='leaderboard-period'),
    path('percentile-rank/', views.get_percentile_rank, name='percentile-rank'),
    
    # Game endpoints
    path('daily-player/', views.get_daily_player_api, name='daily-player'),
    path('players/', views.get_all_players, name='all-players'),
    path('player-names/', views.get_player_names, name='player-names'),
    path('validate-guess/', views.validate_guess, name='validate-guess'),
    path('save-game-result/', views.save_game_result, name='save-game-result'),
    path('health/', views.health_check, name='health-check'),
]