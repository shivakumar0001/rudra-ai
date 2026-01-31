#!/usr/bin/env python3
"""
Rudra AI Video Generation Service
Integrates with Skywork API for video generation
"""

import os
import sys
import json
import time
import requests
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import tempfile
import uuid
from pathlib import Path
import base64
from PIL import Image
import io
from dotenv import load_dotenv

# Try to import MoviePy, but make it optional
try:
    from moviepy.editor import *
    MOVIEPY_AVAILABLE = True
    print("✅ MoviePy available for video creation")
except ImportError:
    MOVIEPY_AVAILABLE = False
    print("⚠️ MoviePy not available, using simple video creation")

import numpy as np

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
CORS(app)

# Video generation cache
video_cache = {}

# Skywork API Configuration
SKYWORK_API = {
    'name': 'Skywork Video AI',
    'endpoint': 'https://api.skywork.ai/v1/video/generate',
    'api_key': os.getenv('SKYWORK_API_KEY'),
    'available': False
}

def check_skywork_availability():
    """Check if Skywork API is available"""
    api_key = os.getenv('SKYWORK_API_KEY')
    if api_key:
        SKYWORK_API['api_key'] = api_key
        SKYWORK_API['available'] = True
        print(f"✅ Skywork Video AI available with key: {api_key[:20]}...")
        return True
    else:
        print("❌ Skywork API key not found")
        return False

def generate_skywork_video(prompt, duration=5):
    """Generate video using Skywork API"""
    try:
        if not SKYWORK_API['available']:
            return None, "Skywork API not available"
        
        headers = {
            'Authorization': f'Bearer {SKYWORK_API["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'prompt': prompt,
            'duration': duration,
            'resolution': '1024x576',
            'fps': 24,
            'model': 'skywork-video-v1'
        }
        
        print(f"🎬 Generating video with Skywork: {prompt}")
        
        response = requests.post(
            SKYWORK_API['endpoint'],
            headers=headers,
            json=payload,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            if 'video_url' in result:
                return result['video_url'], None
            elif 'task_id' in result:
                # Poll for completion
                return poll_skywork_task(result['task_id'])
        else:
            print(f"❌ Skywork API error: {response.status_code} - {response.text}")
            return None, f"Skywork API error: {response.status_code}"
            
    except Exception as e:
        print(f"❌ Error generating Skywork video: {str(e)}")
        return None, str(e)

def poll_skywork_task(task_id, max_attempts=30):
    """Poll Skywork API for task completion"""
    try:
        headers = {
            'Authorization': f'Bearer {SKYWORK_API["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        for attempt in range(max_attempts):
            response = requests.get(
                f'https://api.skywork.ai/v1/video/task/{task_id}',
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                status = result.get('status', 'unknown')
                
                if status == 'completed':
                    return result.get('video_url'), None
                elif status == 'failed':
                    return None, result.get('error', 'Video generation failed')
                elif status in ['pending', 'processing']:
                    print(f"🔄 Video generation in progress... ({attempt + 1}/{max_attempts})")
                    time.sleep(10)
                else:
                    print(f"⚠️ Unknown status: {status}")
                    time.sleep(5)
            else:
                print(f"❌ Error polling task: {response.status_code}")
                time.sleep(5)
        
        return None, "Video generation timed out"
        
    except Exception as e:
        print(f"❌ Error polling Skywork task: {str(e)}")
        return None, str(e)

def create_fallback_video(prompt):
    """Create a simple fallback video with text"""
    try:
        # Create a simple video with text overlay
        video_id = str(uuid.uuid4())
        video_filename = f"video_{video_id}.mp4"
        video_path = os.path.join(tempfile.gettempdir(), video_filename)
        
        if MOVIEPY_AVAILABLE:
            # Create a text clip
            txt_clip = TextClip(
                f"Video: {prompt[:50]}...",
                fontsize=50,
                color='white',
                font='Arial-Bold'
            ).set_duration(5).set_position('center')
            
            # Create a colored background
            bg_clip = ColorClip(size=(1024, 576), color=(64, 128, 255), duration=5)
            
            # Composite the clips
            final_clip = CompositeVideoClip([bg_clip, txt_clip])
            final_clip.write_videofile(video_path, fps=24, verbose=False, logger=None)
            final_clip.close()
        else:
            # Create a simple placeholder file
            with open(video_path, 'wb') as f:
                f.write(b'Placeholder video content')
        
        return video_path, None
        
    except Exception as e:
        print(f"❌ Error creating fallback video: {str(e)}")
        return None, str(e)

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Rudra AI Video Generation',
        'skywork_available': SKYWORK_API['available'],
        'timestamp': time.time()
    })

@app.route('/generate-video', methods=['POST'])
def generate_video():
    """Generate video from text prompt"""
    try:
        data = request.get_json()
        prompt = data.get('prompt', '').strip()
        duration = data.get('duration', 5)
        
        if not prompt:
            return jsonify({
                'success': False,
                'error': 'Prompt is required'
            }), 400
        
        print(f"🎬 Video generation request: {prompt}")
        
        # Try Skywork API first
        if SKYWORK_API['available']:
            video_url, error = generate_skywork_video(prompt, duration)
            if video_url:
                return jsonify({
                    'success': True,
                    'video_url': video_url,
                    'provider': 'Skywork AI',
                    'prompt': prompt,
                    'duration': duration
                })
            else:
                print(f"⚠️ Skywork failed: {error}")
        
        # Fallback to simple video creation
        print("🔄 Using fallback video creation...")
        video_path, error = create_fallback_video(prompt)
        
        if video_path and os.path.exists(video_path):
            # Store in cache for serving
            video_id = str(uuid.uuid4())
            video_cache[video_id] = {
                'path': video_path,
                'prompt': prompt,
                'created': time.time()
            }
            
            return jsonify({
                'success': True,
                'video_url': f'/serve-video/{video_id}',
                'provider': 'Rudra AI Fallback',
                'prompt': prompt,
                'duration': duration
            })
        else:
            return jsonify({
                'success': False,
                'error': error or 'Failed to generate video'
            }), 500
            
    except Exception as e:
        print(f"❌ Error in generate_video: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/serve-video/<video_id>', methods=['GET'])
def serve_video(video_id):
    """Serve generated video"""
    try:
        if video_id in video_cache:
            video_info = video_cache[video_id]
            video_path = video_info['path']
            
            if os.path.exists(video_path):
                return send_file(
                    video_path,
                    mimetype='video/mp4',
                    as_attachment=False,
                    download_name=f'rudra_ai_video_{video_id}.mp4'
                )
        
        return jsonify({
            'success': False,
            'error': 'Video not found'
        }), 404
        
    except Exception as e:
        print(f"❌ Error serving video: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/video-status', methods=['GET'])
def video_status():
    """Get video generation service status"""
    return jsonify({
        'service': 'Rudra AI Video Generation',
        'skywork_available': SKYWORK_API['available'],
        'cached_videos': len(video_cache),
        'moviepy_available': MOVIEPY_AVAILABLE,
        'supported_formats': ['mp4'],
        'max_duration': 30,
        'timestamp': time.time()
    })

if __name__ == '__main__':
    print("🚀 Starting Rudra AI Video Generation Service...")
    
    # Check API availability
    check_skywork_availability()
    
    print(f"🎬 Video Generation Service Status:")
    print(f"   • Skywork AI: {'✅ Available' if SKYWORK_API['available'] else '❌ Not Available'}")
    print(f"   • MoviePy: {'✅ Available' if MOVIEPY_AVAILABLE else '❌ Not Available'}")
    print(f"   • Fallback: ✅ Always Available")
    
    print("🚀 Video Generation Service starting on http://localhost:5004")
    app.run(host='0.0.0.0', port=5004, debug=False)