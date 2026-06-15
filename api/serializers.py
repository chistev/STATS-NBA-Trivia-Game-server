from rest_framework import serializers
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from .models import Player, GameSession, GlobalStats, User, LeaderboardEntry


class UserSerializer(serializers.ModelSerializer):
    win_rate = serializers.ReadOnlyField()
    average_score = serializers.ReadOnlyField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'total_games_played', 'total_wins', 
                  'total_score', 'best_streak', 'current_streak', 'win_rate', 
                  'average_score', 'created_at']
        read_only_fields = ['id', 'created_at']


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    password_confirm = serializers.CharField(write_only=True, min_length=6)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password_confirm']
    
    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Passwords do not match")
        return data
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password']
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, data):
        user = authenticate(username=data['username'], password=data['password'])
        if not user:
            raise serializers.ValidationError("Invalid username or password")
        if not user.is_active:
            raise serializers.ValidationError("User account is disabled")
        
        refresh = RefreshToken.for_user(user)
        return {
            'user': UserSerializer(user).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }


class PlayerSerializer(serializers.ModelSerializer):
    clues = serializers.SerializerMethodField()
    stats = serializers.SerializerMethodField()
    
    class Meta:
        model = Player
        fields = ['id', 'name', 'position', 'team', 'height', 'clues', 'stats']
    
    def get_clues(self, obj):
        return obj.get_clues()
    
    def get_stats(self, obj):
        return obj.get_stats()


class GameSessionSerializer(serializers.ModelSerializer):
    player_name = serializers.ReadOnlyField(source='player.name')
    
    class Meta:
        model = GameSession
        fields = ['id', 'date', 'won', 'guesses_count', 'clues_revealed_count', 'score', 'player_name', 'time_taken_seconds']


class LeaderboardEntrySerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    win_rate = serializers.ReadOnlyField(source='user.win_rate')
    
    class Meta:
        model = LeaderboardEntry
        fields = ['rank', 'username', 'score', 'win_rate', 'games_played', 'period']


class GlobalStatsSerializer(serializers.ModelSerializer):
    class Meta:
        model = GlobalStats
        fields = ['date', 'total_plays', 'total_wins', 'total_unique_users', 
                  'average_score', 'average_guesses', 'score_percentiles', 'guesses_percentiles']


class GuessValidationSerializer(serializers.Serializer):
    guess = serializers.CharField(max_length=100)
    session_id = serializers.CharField(max_length=100, required=False)
    time_taken = serializers.IntegerField(required=False)  # Optional time tracking