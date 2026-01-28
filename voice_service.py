#!/usr/bin/env python3
"""
AI Chatbot Voice Service
Provides text-to-speech capabilities for the chatbot
"""

import os
import sys
import json
import time
import threading
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import pyttsx3
import tempfile
import uuid
from pathlib import Path

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Initialize TTS engine
tts_engine = None
voice_cache = {}

def init_tts_engine():
    """Initialize the TTS engine with optimal settings"""
    global tts_engine
    try:
        tts_engine = pyttsx3.init()
        
        # Get available voices
        voices = tts_engine.getProperty('voices')
        
        # Try to set a good voice (prefer female voice if available)
        if voices:
            for voice in voices:
                if 'female' in voice.name.lower() or 'zira' in voice.name.lower() or 'hazel' in voice.name.lower():
                    tts_engine.setProperty('voice', voice.id)
                    break
            else:
                # If no female voice found, use the first available
                tts_engine.setProperty('voice', voices[0].id)
        
        # Set speech rate (words per minute)
        tts_engine.setProperty('rate', 180)  # Slightly faster than default
        
        # Set volume (0.0 to 1.0)
        tts_engine.setProperty('volume', 0.9)
        
        print("✅ TTS Engine initialized successfully")
        return True
        
    except Exception as e:
        print(f"❌ Failed to initialize TTS engine: {e}")
        return False

def clean_text_for_speech(text):
    """Clean text to make it more suitable for speech synthesis"""
    # Remove markdown formatting
    text = text.replace('**', '')
    text = text.replace('*', '')
    text = text.replace('_', '')
    text = text.replace('#', '')
    text = text.replace('`', '')
    
    # Replace common symbols with words
    text = text.replace('&', 'and')
    text = text.replace('@', 'at')
    text = text.replace('%', 'percent')
    text = text.replace('$', 'dollars')
    text = text.replace('€', 'euros')
    text = text.replace('£', 'pounds')
    
    # Remove URLs
    import re
    text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
    
    # Remove extra whitespace
    text = ' '.join(text.split())
    
    # Limit length for better speech
    if len(text) > 500:
        text = text[:500] + "..."
    
    return text

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'AI Chatbot Voice Service',
        'tts_available': tts_engine is not None
    })

@app.route('/voices', methods=['GET'])
def get_voices():
    """Get available voices"""
    try:
        if not tts_engine:
            return jsonify({'error': 'TTS engine not initialized'}), 500
        
        voices = tts_engine.getProperty('voices')
        voice_list = []
        
        for voice in voices:
            voice_info = {
                'id': voice.id,
                'name': voice.name,
                'gender': 'female' if 'female' in voice.name.lower() else 'male',
                'language': getattr(voice, 'languages', ['en'])
            }
            voice_list.append(voice_info)
        
        return jsonify({
            'voices': voice_list,
            'current_voice': tts_engine.getProperty('voice')
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/speak', methods=['POST'])
def text_to_speech():
    """Convert text to speech and return audio file"""
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({'error': 'Text is required'}), 400
        
        text = data['text']
        voice_id = data.get('voice_id')
        rate = data.get('rate', 180)
        volume = data.get('volume', 0.9)
        
        if not text.strip():
            return jsonify({'error': 'Text cannot be empty'}), 400
        
        # Clean text for better speech
        clean_text = clean_text_for_speech(text)
        
        if not tts_engine:
            return jsonify({'error': 'TTS engine not available'}), 500
        
        # Set voice if specified
        if voice_id:
            tts_engine.setProperty('voice', voice_id)
        
        # Set rate and volume
        tts_engine.setProperty('rate', max(50, min(300, rate)))
        tts_engine.setProperty('volume', max(0.0, min(1.0, volume)))
        
        # Generate unique filename
        audio_id = str(uuid.uuid4())
        temp_dir = tempfile.gettempdir()
        audio_file = os.path.join(temp_dir, f"tts_{audio_id}.wav")
        
        # Generate speech
        tts_engine.save_to_file(clean_text, audio_file)
        tts_engine.runAndWait()
        
        # Check if file was created
        if not os.path.exists(audio_file):
            return jsonify({'error': 'Failed to generate audio file'}), 500
        
        # Store in cache for cleanup
        voice_cache[audio_id] = {
            'file': audio_file,
            'created': time.time(),
            'text': clean_text[:100]  # Store first 100 chars for reference
        }
        
        return jsonify({
            'success': True,
            'audio_id': audio_id,
            'text': clean_text,
            'duration_estimate': len(clean_text.split()) * 0.5,  # Rough estimate
            'download_url': f'/audio/{audio_id}'
        })
        
    except Exception as e:
        print(f"TTS Error: {e}")
        return jsonify({'error': f'TTS generation failed: {str(e)}'}), 500

@app.route('/audio/<audio_id>', methods=['GET'])
def get_audio(audio_id):
    """Serve generated audio file"""
    try:
        if audio_id not in voice_cache:
            return jsonify({'error': 'Audio file not found'}), 404
        
        audio_file = voice_cache[audio_id]['file']
        
        if not os.path.exists(audio_file):
            return jsonify({'error': 'Audio file no longer exists'}), 404
        
        return send_file(
            audio_file,
            mimetype='audio/wav',
            as_attachment=False,
            download_name=f'speech_{audio_id}.wav'
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/cleanup', methods=['POST'])
def cleanup_old_files():
    """Clean up old audio files"""
    try:
        current_time = time.time()
        cleaned_count = 0
        
        # Remove files older than 1 hour
        for audio_id, info in list(voice_cache.items()):
            if current_time - info['created'] > 3600:  # 1 hour
                try:
                    if os.path.exists(info['file']):
                        os.remove(info['file'])
                    del voice_cache[audio_id]
                    cleaned_count += 1
                except Exception as e:
                    print(f"Error cleaning up {audio_id}: {e}")
        
        return jsonify({
            'success': True,
            'cleaned_files': cleaned_count,
            'remaining_files': len(voice_cache)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def cleanup_thread():
    """Background thread to clean up old files"""
    while True:
        try:
            time.sleep(1800)  # Run every 30 minutes
            cleanup_old_files()
        except Exception as e:
            print(f"Cleanup thread error: {e}")

if __name__ == '__main__':
    print("🎤 Starting AI Chatbot Voice Service...")
    
    # Initialize TTS engine
    if not init_tts_engine():
        print("❌ Failed to initialize TTS engine. Exiting.")
        sys.exit(1)
    
    # Start cleanup thread
    cleanup_thread_obj = threading.Thread(target=cleanup_thread, daemon=True)
    cleanup_thread_obj.start()
    
    print("🚀 Voice service starting on http://localhost:5001")
    print("📝 Available endpoints:")
    print("   GET  /health - Health check")
    print("   GET  /voices - List available voices")
    print("   POST /speak  - Convert text to speech")
    print("   GET  /audio/<id> - Download audio file")
    print("   POST /cleanup - Clean up old files")
    
    # Run the Flask app
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=False,
        threaded=True
    )