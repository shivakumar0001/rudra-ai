#!/usr/bin/env python3
"""
AI Chatbot Advanced Features Service
Provides innovative AI-powered features using Python
"""

import os
import sys
import json
import time
import threading
import random
import re
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
from textblob import TextBlob
import requests
from collections import defaultdict, Counter
import hashlib

app = Flask(__name__)
CORS(app)

# Initialize databases and services
DB_PATH = 'ai_features.db'
conversation_memory = defaultdict(list)
user_profiles = {}
emotion_history = defaultdict(list)
topic_trends = Counter()

def init_database():
    """Initialize the AI features database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # User profiles table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id TEXT PRIMARY KEY,
            personality_type TEXT,
            interests TEXT,
            communication_style TEXT,
            emotion_pattern TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Conversation analytics table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversation_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            message TEXT,
            emotion TEXT,
            sentiment_score REAL,
            topics TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Smart suggestions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS smart_suggestions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            suggestion_type TEXT,
            suggestion_text TEXT,
            context TEXT,
            used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Mood tracking table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mood_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            mood TEXT,
            energy_level INTEGER,
            stress_level INTEGER,
            happiness_score REAL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ AI Features database initialized")

def analyze_emotion(text):
    """Analyze emotion from text using multiple techniques"""
    try:
        # Basic sentiment analysis
        blob = TextBlob(text)
        sentiment = blob.sentiment
        
        # Emotion keywords mapping
        emotion_keywords = {
            'happy': ['happy', 'joy', 'excited', 'great', 'awesome', 'wonderful', 'amazing', 'fantastic', 'love', 'perfect'],
            'sad': ['sad', 'depressed', 'down', 'upset', 'disappointed', 'hurt', 'crying', 'terrible', 'awful', 'horrible'],
            'angry': ['angry', 'mad', 'furious', 'annoyed', 'frustrated', 'irritated', 'hate', 'stupid', 'ridiculous'],
            'anxious': ['worried', 'nervous', 'anxious', 'scared', 'afraid', 'concerned', 'stress', 'panic', 'overwhelmed'],
            'excited': ['excited', 'thrilled', 'pumped', 'energetic', 'enthusiastic', 'eager', 'can\'t wait'],
            'confused': ['confused', 'lost', 'don\'t understand', 'unclear', 'puzzled', 'bewildered'],
            'grateful': ['thank', 'grateful', 'appreciate', 'thankful', 'blessed', 'lucky'],
            'curious': ['curious', 'wonder', 'interested', 'how', 'why', 'what', 'tell me more']
        }
        
        text_lower = text.lower()
        emotion_scores = {}
        
        for emotion, keywords in emotion_keywords.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            if score > 0:
                emotion_scores[emotion] = score
        
        # Determine primary emotion
        if emotion_scores:
            primary_emotion = max(emotion_scores, key=emotion_scores.get)
        elif sentiment.polarity > 0.3:
            primary_emotion = 'happy'
        elif sentiment.polarity < -0.3:
            primary_emotion = 'sad'
        else:
            primary_emotion = 'neutral'
        
        return {
            'primary_emotion': primary_emotion,
            'sentiment_score': sentiment.polarity,
            'confidence': sentiment.subjectivity,
            'emotion_scores': emotion_scores,
            'intensity': abs(sentiment.polarity)
        }
        
    except Exception as e:
        print(f"Emotion analysis error: {e}")
        return {
            'primary_emotion': 'neutral',
            'sentiment_score': 0.0,
            'confidence': 0.0,
            'emotion_scores': {},
            'intensity': 0.0
        }

def extract_topics(text):
    """Extract topics and keywords from text"""
    try:
        blob = TextBlob(text)
        
        # Extract noun phrases as topics
        topics = []
        for phrase in blob.noun_phrases:
            if len(phrase) > 2:  # Filter out very short phrases
                topics.append(phrase.lower())
        
        # Extract important words (nouns, adjectives)
        important_words = []
        for word, pos in blob.tags:
            if pos in ['NN', 'NNS', 'NNP', 'NNPS', 'JJ', 'JJR', 'JJS'] and len(word) > 3:
                important_words.append(word.lower())
        
        return {
            'topics': topics[:5],  # Top 5 topics
            'keywords': important_words[:10],  # Top 10 keywords
            'entities': list(set(topics + important_words))
        }
        
    except Exception as e:
        print(f"Topic extraction error: {e}")
        return {'topics': [], 'keywords': [], 'entities': []}

def analyze_personality(user_messages):
    """Analyze user personality from conversation history"""
    try:
        if len(user_messages) < 3:
            return {'type': 'unknown', 'traits': [], 'confidence': 0.0}
        
        combined_text = ' '.join(user_messages[-10:])  # Last 10 messages
        blob = TextBlob(combined_text)
        
        # Personality indicators
        traits = {
            'extroverted': 0,
            'introverted': 0,
            'analytical': 0,
            'creative': 0,
            'optimistic': 0,
            'pessimistic': 0,
            'detail_oriented': 0,
            'big_picture': 0
        }
        
        # Analyze patterns
        text_lower = combined_text.lower()
        
        # Extroversion indicators
        extrovert_words = ['people', 'friends', 'party', 'social', 'group', 'team', 'together', 'share']
        introvert_words = ['alone', 'quiet', 'myself', 'private', 'individual', 'personal', 'solo']
        
        traits['extroverted'] = sum(1 for word in extrovert_words if word in text_lower)
        traits['introverted'] = sum(1 for word in introvert_words if word in text_lower)
        
        # Analytical vs Creative
        analytical_words = ['analyze', 'data', 'logic', 'reason', 'facts', 'statistics', 'research', 'study']
        creative_words = ['create', 'imagine', 'art', 'design', 'creative', 'inspiration', 'dream', 'vision']
        
        traits['analytical'] = sum(1 for word in analytical_words if word in text_lower)
        traits['creative'] = sum(1 for word in creative_words if word in text_lower)
        
        # Optimism vs Pessimism
        optimistic_words = ['great', 'awesome', 'amazing', 'perfect', 'wonderful', 'excellent', 'fantastic']
        pessimistic_words = ['terrible', 'awful', 'horrible', 'worst', 'hate', 'stupid', 'ridiculous']
        
        traits['optimistic'] = sum(1 for word in optimistic_words if word in text_lower)
        traits['pessimistic'] = sum(1 for word in pessimistic_words if word in text_lower)
        
        # Determine primary personality type
        if traits['extroverted'] > traits['introverted']:
            social_type = 'extroverted'
        elif traits['introverted'] > traits['extroverted']:
            social_type = 'introverted'
        else:
            social_type = 'ambivert'
        
        if traits['analytical'] > traits['creative']:
            thinking_type = 'analytical'
        elif traits['creative'] > traits['analytical']:
            thinking_type = 'creative'
        else:
            thinking_type = 'balanced'
        
        personality_type = f"{social_type}_{thinking_type}"
        
        # Calculate confidence based on message count and trait strength
        confidence = min(len(user_messages) / 20.0, 1.0)  # Max confidence at 20 messages
        
        return {
            'type': personality_type,
            'traits': traits,
            'confidence': confidence,
            'social_tendency': social_type,
            'thinking_style': thinking_type
        }
        
    except Exception as e:
        print(f"Personality analysis error: {e}")
        return {'type': 'unknown', 'traits': {}, 'confidence': 0.0}

def generate_smart_suggestions(user_id, context, conversation_history):
    """Generate smart suggestions based on context and user profile"""
    try:
        suggestions = []
        
        # Context-based suggestions
        context_lower = context.lower()
        
        # Image generation suggestions
        if 'image' in context_lower or 'picture' in context_lower or 'generate' in context_lower:
            image_suggestions = [
                "Generate a futuristic cityscape at sunset",
                "Create an image of a magical forest with glowing creatures",
                "Design a minimalist workspace setup",
                "Generate a cozy coffee shop interior",
                "Create an abstract art piece with vibrant colors"
            ]
            suggestions.extend(random.sample(image_suggestions, 2))
        
        # Video generation suggestions
        if 'video' in context_lower or 'animate' in context_lower:
            video_suggestions = [
                "Create a video of ocean waves at sunset",
                "Generate a time-lapse of clouds moving",
                "Animate a peaceful mountain landscape",
                "Create a video of falling autumn leaves",
                "Generate a starry night sky animation"
            ]
            suggestions.extend(random.sample(video_suggestions, 2))
        
        # Conversation suggestions based on recent topics
        recent_topics = []
        for msg in conversation_history[-5:]:
            topics = extract_topics(msg)
            recent_topics.extend(topics['topics'])
        
        if recent_topics:
            topic_suggestions = [
                f"Tell me more about {random.choice(recent_topics)}",
                f"What's interesting about {random.choice(recent_topics)}?",
                f"Can you explain {random.choice(recent_topics)} in simple terms?"
            ]
            suggestions.extend(random.sample(topic_suggestions, 1))
        
        # General helpful suggestions
        general_suggestions = [
            "What's the weather like today?",
            "Tell me a fun fact",
            "Help me brainstorm ideas for a project",
            "Explain a complex topic simply",
            "What are some productivity tips?",
            "Recommend a good book or movie",
            "Help me write a creative story",
            "What are some healthy recipes?"
        ]
        
        if len(suggestions) < 3:
            suggestions.extend(random.sample(general_suggestions, 3 - len(suggestions)))
        
        return suggestions[:5]  # Return top 5 suggestions
        
    except Exception as e:
        print(f"Smart suggestions error: {e}")
        return ["How can I help you today?", "What would you like to know?", "Tell me about yourself"]

def calculate_mood_score(emotion_history):
    """Calculate overall mood score from emotion history"""
    try:
        if not emotion_history:
            return {'mood': 'neutral', 'score': 0.5, 'trend': 'stable'}
        
        # Weight recent emotions more heavily
        weighted_scores = []
        for i, emotion_data in enumerate(emotion_history[-10:]):  # Last 10 emotions
            weight = (i + 1) / 10.0  # More recent = higher weight
            score = emotion_data.get('sentiment_score', 0.0)
            weighted_scores.append(score * weight)
        
        avg_score = sum(weighted_scores) / len(weighted_scores) if weighted_scores else 0.0
        
        # Determine mood category
        if avg_score > 0.3:
            mood = 'positive'
        elif avg_score < -0.3:
            mood = 'negative'
        else:
            mood = 'neutral'
        
        # Calculate trend
        if len(emotion_history) >= 3:
            recent_avg = sum(e.get('sentiment_score', 0) for e in emotion_history[-3:]) / 3
            older_avg = sum(e.get('sentiment_score', 0) for e in emotion_history[-6:-3]) / 3 if len(emotion_history) >= 6 else recent_avg
            
            if recent_avg > older_avg + 0.1:
                trend = 'improving'
            elif recent_avg < older_avg - 0.1:
                trend = 'declining'
            else:
                trend = 'stable'
        else:
            trend = 'stable'
        
        return {
            'mood': mood,
            'score': (avg_score + 1) / 2,  # Normalize to 0-1
            'trend': trend,
            'confidence': min(len(emotion_history) / 10.0, 1.0)
        }
        
    except Exception as e:
        print(f"Mood calculation error: {e}")
        return {'mood': 'neutral', 'score': 0.5, 'trend': 'stable'}

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'AI Features Service',
        'features': ['emotion_analysis', 'personality_analysis', 'smart_suggestions', 'mood_tracking']
    })

@app.route('/analyze/emotion', methods=['POST'])
def analyze_emotion_endpoint():
    """Analyze emotion from text"""
    try:
        data = request.get_json()
        text = data.get('text', '')
        user_id = data.get('user_id', 'anonymous')
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        # Analyze emotion
        emotion_result = analyze_emotion(text)
        
        # Store in database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        topics = extract_topics(text)
        
        cursor.execute('''
            INSERT INTO conversation_analytics 
            (user_id, message, emotion, sentiment_score, topics)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            user_id,
            text,
            emotion_result['primary_emotion'],
            emotion_result['sentiment_score'],
            json.dumps(topics['topics'])
        ))
        
        conn.commit()
        conn.close()
        
        # Update emotion history
        emotion_history[user_id].append(emotion_result)
        if len(emotion_history[user_id]) > 50:  # Keep last 50 emotions
            emotion_history[user_id] = emotion_history[user_id][-50:]
        
        return jsonify({
            'success': True,
            'emotion': emotion_result,
            'topics': topics
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/analyze/personality', methods=['POST'])
def analyze_personality_endpoint():
    """Analyze user personality"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'anonymous')
        messages = data.get('messages', [])
        
        if not messages:
            return jsonify({'error': 'Messages are required'}), 400
        
        # Analyze personality
        personality = analyze_personality(messages)
        
        # Store/update user profile
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO user_profiles 
            (user_id, personality_type, interests, communication_style, updated_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            user_id,
            personality['type'],
            json.dumps(personality.get('traits', {})),
            personality.get('social_tendency', 'unknown'),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'personality': personality
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/suggestions/smart', methods=['POST'])
def smart_suggestions_endpoint():
    """Generate smart suggestions"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'anonymous')
        context = data.get('context', '')
        conversation_history = data.get('conversation_history', [])
        
        # Generate suggestions
        suggestions = generate_smart_suggestions(user_id, context, conversation_history)
        
        # Store suggestions
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        for suggestion in suggestions:
            cursor.execute('''
                INSERT INTO smart_suggestions 
                (user_id, suggestion_type, suggestion_text, context)
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'contextual', suggestion, context))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'suggestions': suggestions
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/mood/track', methods=['POST'])
def track_mood_endpoint():
    """Track user mood over time"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'anonymous')
        
        # Calculate mood from emotion history
        user_emotions = emotion_history.get(user_id, [])
        mood_data = calculate_mood_score(user_emotions)
        
        # Store mood data
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO mood_tracking 
            (user_id, mood, energy_level, stress_level, happiness_score)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            user_id,
            mood_data['mood'],
            int(mood_data['score'] * 100),  # Energy level 0-100
            max(0, int((1 - mood_data['score']) * 100)),  # Stress level (inverse of happiness)
            mood_data['score']
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'mood': mood_data,
            'recommendations': get_mood_recommendations(mood_data)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def get_mood_recommendations(mood_data):
    """Get recommendations based on mood"""
    mood = mood_data['mood']
    trend = mood_data['trend']
    
    recommendations = []
    
    if mood == 'negative':
        recommendations = [
            "Try some relaxation techniques or deep breathing",
            "Listen to uplifting music or watch something funny",
            "Take a short walk or do some light exercise",
            "Talk to a friend or family member",
            "Practice gratitude by listing three good things from today"
        ]
    elif mood == 'positive':
        recommendations = [
            "Great mood! Consider sharing your positivity with others",
            "This is a good time for creative activities",
            "Use this energy for productive tasks",
            "Celebrate your achievements, big or small",
            "Help someone else - spreading joy multiplies it"
        ]
    else:  # neutral
        recommendations = [
            "Try something new to spark interest",
            "Set a small, achievable goal for today",
            "Connect with nature, even if just looking outside",
            "Do something creative or learn something new",
            "Practice mindfulness or meditation"
        ]
    
    if trend == 'declining':
        recommendations.append("Consider what might be affecting your mood and address it")
    elif trend == 'improving':
        recommendations.append("Keep doing what you're doing - you're on the right track!")
    
    return random.sample(recommendations, min(3, len(recommendations)))

@app.route('/analytics/dashboard', methods=['GET'])
def analytics_dashboard():
    """Get comprehensive analytics dashboard data"""
    try:
        user_id = request.args.get('user_id', 'anonymous')
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get conversation analytics
        cursor.execute('''
            SELECT emotion, COUNT(*) as count, AVG(sentiment_score) as avg_sentiment
            FROM conversation_analytics 
            WHERE user_id = ? AND timestamp > datetime('now', '-7 days')
            GROUP BY emotion
        ''', (user_id,))
        
        emotion_stats = cursor.fetchall()
        
        # Get mood trends
        cursor.execute('''
            SELECT DATE(timestamp) as date, AVG(happiness_score) as avg_happiness
            FROM mood_tracking 
            WHERE user_id = ? AND timestamp > datetime('now', '-30 days')
            GROUP BY DATE(timestamp)
            ORDER BY date
        ''', (user_id,))
        
        mood_trends = cursor.fetchall()
        
        # Get personality profile
        cursor.execute('''
            SELECT personality_type, interests, communication_style
            FROM user_profiles 
            WHERE user_id = ?
        ''', (user_id,))
        
        profile = cursor.fetchone()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'analytics': {
                'emotion_distribution': [{'emotion': e[0], 'count': e[1], 'avg_sentiment': e[2]} for e in emotion_stats],
                'mood_trends': [{'date': m[0], 'happiness': m[1]} for m in mood_trends],
                'personality_profile': {
                    'type': profile[0] if profile else 'unknown',
                    'interests': json.loads(profile[1]) if profile and profile[1] else {},
                    'communication_style': profile[2] if profile else 'unknown'
                } if profile else None,
                'total_conversations': len(emotion_history.get(user_id, [])),
                'current_mood': calculate_mood_score(emotion_history.get(user_id, []))
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🧠 Starting AI Features Service...")
    
    # Initialize database
    init_database()
    
    print("🚀 AI Features service starting on http://localhost:5002")
    print("🔬 Available features:")
    print("   • Emotion Analysis")
    print("   • Personality Profiling") 
    print("   • Smart Suggestions")
    print("   • Mood Tracking")
    print("   • Analytics Dashboard")
    
    # Run the Flask app
    app.run(
        host='0.0.0.0',
        port=5002,
        debug=False,
        threaded=True
    )