from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db.models import Count, Avg, Q, F
from datetime import datetime, timedelta
from .models import Player, GameSession, GlobalStats, User, LeaderboardEntry
from .serializers import (
    PlayerSerializer, GuessValidationSerializer, GameSessionSerializer,
    UserSerializer, RegisterSerializer, LoginSerializer,
    LeaderboardEntrySerializer, GlobalStatsSerializer
)
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
import random
from decimal import Decimal

# ============ AUTHENTICATION VIEWS ============

@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    """Register a new user"""
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        refresh_token = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'refresh': str(refresh_token),
            'access': str(refresh_token.access_token),
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    """Login user and return JWT tokens"""
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        return Response(serializer.validated_data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """Logout user (blacklist refresh token)"""
    try:
        refresh_token = request.data.get('refresh')
        if refresh_token:
            token = RefreshToken(refresh_token)
            token.blacklist()
        return Response({'message': 'Successfully logged out'})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_profile(request):
    """Get authenticated user's profile"""
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_stats(request):
    """Get detailed stats for authenticated user"""
    user = request.user
    
    # Get recent games
    recent_games = GameSession.objects.filter(user=user).order_by('-date')[:10]
    
    # Get daily performance
    today = timezone.now().date()
    today_game = GameSession.objects.filter(user=user, date=today).first()
    
    return Response({
        'profile': UserSerializer(user).data,
        'recent_games': GameSessionSerializer(recent_games, many=True).data,
        'today_game': GameSessionSerializer(today_game).data if today_game else None
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_leaderboard(request, period='all_time'):
    """Get leaderboard for specified period"""
    valid_periods = ['all_time', 'monthly', 'weekly']
    if period not in valid_periods:
        return Response({'error': f'Invalid period. Choose from {valid_periods}'}, 
                       status=status.HTTP_400_BAD_REQUEST)
    
    # Get pre-computed leaderboard entries
    leaderboard = LeaderboardEntry.objects.filter(period=period).order_by('rank')[:100]
    serializer = LeaderboardEntrySerializer(leaderboard, many=True)
    
    # Get current user's rank if authenticated
    user_rank = None
    if request.user.is_authenticated:
        try:
            user_entry = LeaderboardEntry.objects.get(user=request.user, period=period)
            user_rank = user_entry.rank
        except LeaderboardEntry.DoesNotExist:
            pass
    
    return Response({
        'period': period,
        'leaderboard': serializer.data,
        'user_rank': user_rank,
        'total_players': LeaderboardEntry.objects.filter(period=period).count()
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_percentile_rank(request):
    """Get user's percentile rank for various metrics"""
    user = request.user if request.user.is_authenticated else None
    
    if not user:
        return Response({
            'message': 'Login to see your percentile rankings',
            'percentiles': None
        })
    
    # Calculate percentiles based on all users
    all_users = User.objects.filter(total_games_played__gt=0)
    total_users = all_users.count()
    
    if total_users == 0:
        return Response({'percentiles': None, 'message': 'Not enough data yet'})
    
    # Get user's metrics
    user_score_avg = user.average_score
    user_win_rate = user.win_rate
    user_streak = user.best_streak
    
    # Calculate percentile ranks
    def calculate_percentile(metric_values, user_value):
        if not metric_values or user_value is None:
            return 0
        better_count = sum(1 for v in metric_values if v > user_value)
        equal_count = sum(1 for v in metric_values if v == user_value)
        percentile = ((better_count + (equal_count / 2)) / len(metric_values)) * 100
        return round(percentile, 1)
    
    # Get all user metrics
    all_scores = [u.average_score for u in all_users]
    all_win_rates = [u.win_rate for u in all_users]
    all_streaks = [u.best_streak for u in all_users]
    
    percentiles = {
        'average_score': calculate_percentile(all_scores, user_score_avg),
        'win_rate': calculate_percentile(all_win_rates, user_win_rate),
        'best_streak': calculate_percentile(all_streaks, user_streak),
        'total_games': calculate_percentile([u.total_games_played for u in all_users], user.total_games_played),
    }
    
    # Get global averages
    global_avg_score = sum(all_scores) / total_users if all_scores else 0
    global_avg_win_rate = sum(all_win_rates) / total_users if all_win_rates else 0
    
    return Response({
        'user_stats': {
            'average_score': user_score_avg,
            'win_rate': user_win_rate,
            'best_streak': user_streak,
            'total_games': user.total_games_played,
        },
        'percentiles': percentiles,
        'global_averages': {
            'average_score': round(global_avg_score, 1),
            'win_rate': round(global_avg_win_rate, 1),
        },
        'total_users': total_users
    })


# ============ GAME VIEWS (Updated with authentication) ============

def get_daily_player():
    """Get the player for today based on day of year"""
    today = timezone.now().date()
    day_of_year = today.timetuple().tm_yday
    total_players = Player.objects.count()
    
    if total_players == 0:
        return None
    
    index = (day_of_year - 1) % total_players
    player = Player.objects.all()[index]
    
    return player, day_of_year, total_players


@api_view(['GET'])
@permission_classes([AllowAny])
def get_daily_player_api(request):
    """API endpoint to get today's player"""
    player, day_of_year, total_players = get_daily_player()
    
    if not player:
        return Response(
            {'error': 'No players found in database. Please run populate_players command.'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    serializer = PlayerSerializer(player)
    return Response({
        'player': serializer.data,
        'day_of_year': day_of_year,
        'total_players': total_players,
        'date': timezone.now().date().isoformat()
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_all_players(request):
    """Get all players (for autocomplete suggestions)"""
    players = Player.objects.all()
    serializer = PlayerSerializer(players, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_player_names(request):
    """Get all player names for autocomplete"""
    players = Player.objects.values_list('name', flat=True)
    return Response(list(players))


@api_view(['POST'])
@permission_classes([AllowAny])
def validate_guess(request):
    """Validate a guess and return comparison feedback"""
    serializer = GuessValidationSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    guess_name = serializer.validated_data['guess']
    session_id = serializer.validated_data.get('session_id')
    
    # Get today's player
    daily_player, _, _ = get_daily_player()
    
    if not daily_player:
        return Response(
            {'error': 'No players found'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    # Find guessed player
    try:
        guessed_player = Player.objects.get(name__iexact=guess_name)
    except Player.DoesNotExist:
        return Response({
            'error': f'Player "{guess_name}" not found in database',
            'is_correct': False
        }, status=status.HTTP_404_NOT_FOUND)
    
    is_correct = guessed_player.id == daily_player.id
    
    # Generate feedback
    feedback = generate_feedback(guessed_player, daily_player)
    
    return Response({
        'is_correct': is_correct,
        'feedback': feedback,
        'guessed_player': PlayerSerializer(guessed_player).data if not is_correct else None
    })


def generate_feedback(guessed_player, actual_player):
    """Generate comparison feedback between guessed and actual player"""
    feedback_items = []
    
    # Team comparison
    if guessed_player.team == actual_player.team:
        feedback_items.append({
            'type': 'correct',
            'label': 'Team',
            'value': guessed_player.team,
            'message': f'✅ Same team! ({guessed_player.team})'
        })
    else:
        feedback_items.append({
            'type': 'wrong',
            'label': 'Team',
            'value': guessed_player.team,
            'message': f'❌ Different team (Actual: {actual_player.team})'
        })
    
    # Position comparison
    if guessed_player.position == actual_player.position:
        feedback_items.append({
            'type': 'correct',
            'label': 'Position',
            'value': guessed_player.position,
            'message': f'✅ Same position! ({guessed_player.position})'
        })
    else:
        feedback_items.append({
            'type': 'wrong',
            'label': 'Position',
            'value': guessed_player.position,
            'message': f'❌ Different position (Actual: {actual_player.position})'
        })
    
    # Height comparison (convert to inches for comparison)
    def height_to_inches(height_str):
        try:
            feet, inches = height_str.replace('"', '').split("'")
            return int(feet) * 12 + int(inches)
        except:
            return 0
    
    guessed_height_inches = height_to_inches(guessed_player.height)
    actual_height_inches = height_to_inches(actual_player.height)
    
    if guessed_height_inches == actual_height_inches:
        feedback_items.append({
            'type': 'correct',
            'label': 'Height',
            'value': guessed_player.height,
            'message': f'✅ Same height! ({guessed_player.height})'
        })
    elif guessed_height_inches > actual_height_inches:
        diff = guessed_height_inches - actual_height_inches
        feedback_items.append({
            'type': 'wrong',
            'label': 'Height',
            'value': guessed_player.height,
            'message': f'📏 Taller by {diff}" (Actual: {actual_player.height})'
        })
    else:
        diff = actual_height_inches - guessed_height_inches
        feedback_items.append({
            'type': 'wrong',
            'label': 'Height',
            'value': guessed_player.height,
            'message': f'📏 Shorter by {diff}" (Actual: {actual_player.height})'
        })
    
    # Points comparison
    if guessed_player.points_per_game == actual_player.points_per_game:
        feedback_items.append({
            'type': 'correct',
            'label': 'PPG',
            'value': float(guessed_player.points_per_game),
            'message': f'✅ Same PPG! ({guessed_player.points_per_game})'
        })
    elif guessed_player.points_per_game > actual_player.points_per_game:
        diff = guessed_player.points_per_game - actual_player.points_per_game
        feedback_items.append({
            'type': 'wrong',
            'label': 'PPG',
            'value': float(guessed_player.points_per_game),
            'message': f'📊 PPG: {guessed_player.points_per_game} (Actual: {actual_player.points_per_game}) - {diff:.1f} higher'
        })
    else:
        diff = actual_player.points_per_game - guessed_player.points_per_game
        feedback_items.append({
            'type': 'wrong',
            'label': 'PPG',
            'value': float(guessed_player.points_per_game),
            'message': f'📊 PPG: {guessed_player.points_per_game} (Actual: {actual_player.points_per_game}) - {diff:.1f} lower'
        })
    
    return feedback_items


@api_view(['POST'])
@permission_classes([AllowAny])
def save_game_result(request):
    """Save game result for analytics and user stats"""
    session_id = request.data.get('session_id')
    player_id = request.data.get('player_id')
    won = request.data.get('won', False)
    guesses_count = request.data.get('guesses_count', 0)
    clues_revealed_count = request.data.get('clues_revealed_count', 0)
    score = request.data.get('score', 0)
    time_taken = request.data.get('time_taken', None)
    
    if not session_id or not player_id:
        return Response(
            {'error': 'session_id and player_id are required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        player = Player.objects.get(id=player_id)
        
        # Check if user is authenticated
        user = request.user if request.user.is_authenticated else None
        
        # Check if already played today
        today = timezone.now().date()
        existing_session = GameSession.objects.filter(
            session_id=session_id if not user else None,
            date=today
        )
        if user:
            existing_session = existing_session.filter(user=user)
        else:
            existing_session = existing_session.filter(session_id=session_id)
        
        if existing_session.exists():
            return Response(
                {'error': 'Already saved game result for today'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create game session
        game_session = GameSession.objects.create(
            user=user,
            session_id=session_id,
            player=player,
            won=won,
            guesses_count=guesses_count,
            clues_revealed_count=clues_revealed_count,
            score=score,
            time_taken_seconds=time_taken
        )
        
        # Update user stats if authenticated
        if user and not existing_session.filter(user=user).exists():
            user.total_games_played += 1
            user.total_score += score
            if won:
                user.total_wins += 1
                # Update average guesses per win
                total_wins_with_guesses = user.total_wins
                user.avg_guesses_per_win = (
                    (user.avg_guesses_per_win * (total_wins_with_guesses - 1) + guesses_count) 
                    / total_wins_with_guesses
                )
            user.total_clues_revealed += clues_revealed_count
            user.update_streak(won)
            user.save()
            
            # Update leaderboard asynchronously (or we can do it here)
            update_leaderboards_for_user(user)
        
        # Update global stats
        update_global_stats(today)
        
        serializer = GameSessionSerializer(game_session)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
        
    except Player.DoesNotExist:
        return Response(
            {'error': 'Player not found'},
            status=status.HTTP_404_NOT_FOUND
        )


def update_global_stats(date):
    """Update global statistics for a given date"""
    # Get or create global stats for today
    stats, created = GlobalStats.objects.get_or_create(date=date)
    
    # Get all games from today
    today_games = GameSession.objects.filter(date=date)
    
    stats.total_plays = today_games.count()
    stats.total_wins = today_games.filter(won=True).count()
    stats.total_unique_users = today_games.filter(user__isnull=False).values('user').distinct().count()
    stats.total_anonymous_plays = today_games.filter(user__isnull=True).count()
    
    if stats.total_plays > 0:
        stats.average_score = today_games.aggregate(Avg('score'))['score__avg'] or 0
        stats.average_guesses = today_games.filter(won=True).aggregate(Avg('guesses_count'))['guesses_count__avg'] or 0
        
        # Calculate percentiles for scores
        scores = list(today_games.values_list('score', flat=True))
        if scores:
            scores.sort()
            stats.score_percentiles = {
                10: scores[int(len(scores) * 0.1)] if len(scores) > 0 else 0,
                25: scores[int(len(scores) * 0.25)] if len(scores) > 0 else 0,
                50: scores[int(len(scores) * 0.5)] if len(scores) > 0 else 0,
                75: scores[int(len(scores) * 0.75)] if len(scores) > 0 else 0,
                90: scores[int(len(scores) * 0.9)] if len(scores) > 0 else 0,
            }
        
        # Calculate percentiles for guesses among winners
        winning_guesses = list(today_games.filter(won=True).values_list('guesses_count', flat=True))
        if winning_guesses:
            winning_guesses.sort()
            stats.guesses_percentiles = {
                10: winning_guesses[int(len(winning_guesses) * 0.1)] if len(winning_guesses) > 0 else 0,
                25: winning_guesses[int(len(winning_guesses) * 0.25)] if len(winning_guesses) > 0 else 0,
                50: winning_guesses[int(len(winning_guesses) * 0.5)] if len(winning_guesses) > 0 else 0,
                75: winning_guesses[int(len(winning_guesses) * 0.75)] if len(winning_guesses) > 0 else 0,
                90: winning_guesses[int(len(winning_guesses) * 0.9)] if len(winning_guesses) > 0 else 0,
            }
    
    stats.save()


def update_leaderboards_for_user(user):
    """Update leaderboard entries for a user"""
    periods = [
        ('all_time', None),
        ('monthly', timezone.now().date().replace(day=1)),
        ('weekly', timezone.now().date() - timedelta(days=timezone.now().date().weekday())),
    ]
    
    for period_name, start_date in periods:
        # Get games for this period
        games = GameSession.objects.filter(user=user)
        if start_date:
            games = games.filter(date__gte=start_date)
        
        total_score = games.aggregate(Sum('score'))['score__sum'] or 0
        total_wins = games.filter(won=True).count()
        total_games = games.count()
        win_rate = (total_wins / total_games * 100) if total_games > 0 else 0
        
        # Calculate rank among all users for this period
        all_users_scores = {}
        for u in User.objects.filter(total_games_played__gt=0):
            u_games = GameSession.objects.filter(user=u)
            if start_date:
                u_games = u_games.filter(date__gte=start_date)
            u_score = u_games.aggregate(Sum('score'))['score__sum'] or 0
            all_users_scores[u.id] = u_score
        
        # Sort by score descending
        sorted_users = sorted(all_users_scores.items(), key=lambda x: x[1], reverse=True)
        rank = next((i + 1 for i, (uid, _) in enumerate(sorted_users) if uid == user.id), len(sorted_users))
        
        # Update or create leaderboard entry
        LeaderboardEntry.objects.update_or_create(
            user=user,
            period=period_name,
            defaults={
                'rank': rank,
                'score': total_score,
                'win_rate': win_rate,
                'games_played': total_games,
            }
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """Health check endpoint"""
    player_count = Player.objects.count()
    user_count = User.objects.count()
    return Response({
        'status': 'healthy',
        'players_in_db': player_count,
        'registered_users': user_count,
        'timestamp': timezone.now().isoformat()
    })