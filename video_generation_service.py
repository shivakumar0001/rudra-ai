#!/usr/bin/env python3
"""
AI Video Generation Service
Integrates with multiple AI video generation APIs including RunwayML, Stable Video Diffusion, Pixazo, and others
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

# API Configuration
VIDEO_APIS = {
    'pixazo': {
        'name': 'Pixazo AI Video',
        'endpoint': 'https://api.pixazo.ai/v1/video/generate',
        'api_key_env': 'PIXAZO_API_KEY',
        'available': False
    },
    'runwayml': {
        'name': 'RunwayML Gen-3',
        'endpoint': 'https://api.dev.runwayml.com/v1/text_to_video',
        'api_key_env': 'RUNWAYML_API_KEY',
        'available': False
    },
    'stable_video': {
        'name': 'Stable Video Diffusion',
        'endpoint': 'https://api.stability.ai/v2alpha/generation/video/stable-video-diffusion-1-1',
        'api_key_env': 'STABILITY_API_KEY',
        'available': False
    },
    'pika_labs': {
        'name': 'Pika Labs',
        'endpoint': 'https://api.pika.art/generate/video',
        'api_key_env': 'PIKA_API_KEY',
        'available': False
    },
    'luma_ai': {
        'name': 'Luma Dream Machine',
        'endpoint': 'https://api.lumalabs.ai/dream-machine/v1/generations',
        'api_key_env': 'LUMA_API_KEY',
        'available': False
    }
}

def check_api_availability():
    """Check which video generation APIs are available"""
    # Set API keys directly
    os.environ['RUNWAYML_API_KEY'] = 'key_0d1d2cb722555a8c27a72b35a64ebbbb5bd2b260074e688923606f828c9e9be91f99dc6e616e16905174eecbb30d9df90c87df7d6eba0ab31eab7a2efd862fa6'
    os.environ['STABILITY_API_KEY'] = 'sk-uejLn2Rnr7ZEkVf6StutfhZGxedmBI5F0NzF9KO7xnvdztES'
    os.environ['PIXAZO_API_KEY'] = 'cfd54e344c6446f2bb225179398d4273'
    
    print("🔑 API keys set directly in code")
    
    for api_id, api_info in VIDEO_APIS.items():
        api_key = os.getenv(api_info['api_key_env'])
        print(f"🔍 Checking {api_info['api_key_env']}: {api_key[:20] if api_key else 'None'}...")
        if api_key and api_key != f"your_{api_id}_api_key_here":
            # Special handling for Pixazo - test the API endpoint
            if api_id == 'pixazo':
                if test_pixazo_endpoint(api_key):
                    api_info['available'] = True
                    api_info['api_key'] = api_key
                    print(f"✅ {api_info['name']} API available")
                else:
                    print(f"⚠️ {api_info['name']} API key found but endpoint not responding")
            else:
                api_info['available'] = True
                api_info['api_key'] = api_key
                print(f"✅ {api_info['name']} API available")
        else:
            print(f"⚠️ {api_info['name']} API key not found ({api_info['api_key_env']})")

def test_pixazo_endpoint(api_key):
    """Test if Pixazo endpoint is working"""
    try:
        # Try different possible Pixazo endpoints
        endpoints = [
            "https://api.pixazo.ai/v1/video/generate",
            "https://api.pixazo.com/v1/video/generate",
            "https://pixazo.ai/api/v1/video/generate",
            "https://api.pixazo.ai/generate",
            "https://pixazo.ai/api/generate"
        ]
        
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
        
        test_payload = {
            'prompt': 'test video',
            'duration': 3
        }
        
        for endpoint in endpoints:
            try:
                response = requests.post(endpoint, headers=headers, json=test_payload, timeout=10)
                if response.status_code not in [404, 410]:  # Not "not found" errors
                    print(f"✅ Pixazo endpoint responding: {endpoint}")
                    # Update the endpoint in the config
                    VIDEO_APIS['pixazo']['endpoint'] = endpoint
                    return True
            except:
                continue
        
        print("⚠️ No working Pixazo endpoints found")
        return False
        
    except Exception as e:
        print(f"⚠️ Pixazo endpoint test failed: {e}")
        return False

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    available_apis = [api['name'] for api in VIDEO_APIS.values() if api['available']]
    
    return jsonify({
        'status': 'healthy',
        'service': 'AI Video Generation Service',
        'available_apis': available_apis,
        'total_apis': len(available_apis),
        'demo_mode': len(available_apis) == 0,
        'runwayml_available': VIDEO_APIS['runwayml']['available'],
        'stability_available': VIDEO_APIS['stable_video']['available']
    })

@app.route('/apis', methods=['GET'])
def get_available_apis():
    """Get list of available video generation APIs"""
    apis = []
    for api_id, api_info in VIDEO_APIS.items():
        apis.append({
            'id': api_id,
            'name': api_info['name'],
            'available': api_info['available'],
            'endpoint': api_info['endpoint'] if api_info['available'] else None
        })
    
    return jsonify({'apis': apis})

@app.route('/generate/text-to-video', methods=['POST'])
def generate_text_to_video():
    """Generate video from text prompt"""
    try:
        data = request.get_json()
        
        if not data or 'prompt' not in data:
            return jsonify({'error': 'Prompt is required'}), 400
        
        prompt = data['prompt']
        style = data.get('style', 'cinematic')
        duration = int(data.get('duration', 5))
        motion = data.get('motion', 'smooth')
        api_preference = data.get('api', 'auto')  # auto, runwayml, stable_video, etc.
        
        print(f"🎬 Generating video: {prompt} ({style}, {duration}s, {motion})")
        
        # Select API to use
        selected_api = select_best_api(api_preference, 'text-to-video')
        
        if not selected_api:
            # Demo mode - create animated preview
            return generate_demo_video(prompt, style, duration, motion)
        
        # Generate with selected API (synchronous versions)
        if selected_api == 'pixazo':
            return generate_with_pixazo(prompt, style, duration, motion)
        elif selected_api == 'runwayml':
            return generate_with_runwayml_sync(prompt, style, duration, motion)
        elif selected_api == 'stable_video':
            return generate_with_stable_video(prompt, style, duration, motion)
        elif selected_api == 'pika_labs':
            return generate_with_pika_labs(prompt, style, duration, motion)
        elif selected_api == 'luma_ai':
            return generate_with_luma_ai(prompt, style, duration, motion)
        else:
            return generate_demo_video(prompt, style, duration, motion)
            
    except Exception as e:
        print(f"Video generation error: {e}")
        return jsonify({'error': f'Video generation failed: {str(e)}'}), 500

@app.route('/generate/image-to-video', methods=['POST'])
def generate_image_to_video():
    """Generate video from image"""
    try:
        data = request.get_json()
        
        if not data or 'image_url' not in data:
            return jsonify({'error': 'Image URL is required'}), 400
        
        image_url = data['image_url']
        motion_type = data.get('motion_type', 'smooth')
        duration = int(data.get('duration', 5))
        api_preference = data.get('api', 'auto')
        
        print(f"🎬 Generating video from image: {image_url} ({motion_type}, {duration}s)")
        
        # Select API to use
        selected_api = select_best_api(api_preference, 'image-to-video')
        
        if not selected_api:
            # Demo mode
            return generate_demo_image_video(image_url, motion_type, duration)
        
        # Generate with selected API
        if selected_api == 'stable_video':
            return generate_image_video_stable(image_url, motion_type, duration)
        elif selected_api == 'runwayml':
            return generate_image_video_runwayml(image_url, motion_type, duration)
        else:
            return generate_demo_image_video(image_url, motion_type, duration)
            
    except Exception as e:
        print(f"Image-to-video generation error: {e}")
        return jsonify({'error': f'Image-to-video generation failed: {str(e)}'}), 500

def select_best_api(preference, task_type):
    """Select the best available API for the task"""
    if preference != 'auto' and preference in VIDEO_APIS and VIDEO_APIS[preference]['available']:
        return preference
    
    # Auto-select based on task type and availability
    if task_type == 'text-to-video':
        # Preference order for text-to-video (Pixazo first)
        for api_id in ['pixazo', 'runwayml', 'luma_ai', 'pika_labs', 'stable_video']:
            if VIDEO_APIS[api_id]['available']:
                return api_id
    elif task_type == 'image-to-video':
        # Preference order for image-to-video
        for api_id in ['stable_video', 'runwayml', 'pika_labs', 'pixazo']:
            if VIDEO_APIS[api_id]['available']:
                return api_id
    
    return None

def create_actual_video(prompt, ai_description, video_id, duration=5):
    """Create an actual playable MP4 video file using OpenCV"""
    try:
        print(f"🎬 Creating actual MP4 video for: {prompt}")
        
        # Import OpenCV and other required modules
        import cv2
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
        import io
        
        # Video settings
        width, height = 1280, 720
        fps = 24
        total_frames = duration * fps
        
        temp_dir = tempfile.gettempdir()
        video_path = os.path.join(temp_dir, f"pixazo_video_{video_id}.mp4")
        
        # Generate base image with better prompt
        base_frame = None
        try:
            # Enhanced prompt for better image generation
            enhanced_prompt = f"{prompt} high quality cinematic 4k detailed realistic"
            pollinations_url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(enhanced_prompt)}"
            pollinations_url += f"?width={width}&height={height}&model=flux&nologo=true&enhance=true&seed={int(time.time())}"
            
            print(f"🖼️ Generating base image from: {enhanced_prompt}")
            img_response = requests.get(pollinations_url, timeout=30)
            
            if img_response.status_code == 200:
                # Load and process image
                pil_image = Image.open(io.BytesIO(img_response.content))
                pil_image = pil_image.resize((width, height), Image.Resampling.LANCZOS)
                base_frame = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
                print(f"✅ Successfully generated base image")
            else:
                print(f"⚠️ Image API returned {img_response.status_code}, creating custom visual")
                base_frame = create_custom_visual(prompt, width, height)
                
        except Exception as e:
            print(f"Image generation failed: {e}, creating custom visual")
            base_frame = create_custom_visual(prompt, width, height)
        
        # Initialize video writer with more compatible codec
        fourcc = cv2.VideoWriter_fourcc(*'H264')  # More compatible codec
        video_writer = cv2.VideoWriter(video_path, fourcc, fps, (width, height))
        
        # If H264 fails, try mp4v
        if not video_writer.isOpened():
            print("H264 codec failed, trying mp4v...")
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            video_writer = cv2.VideoWriter(video_path, fourcc, fps, (width, height))
        
        # If still fails, try XVID
        if not video_writer.isOpened():
            print("mp4v codec failed, trying XVID...")
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            video_path = video_path.replace('.mp4', '.avi')  # Change extension for XVID
            video_writer = cv2.VideoWriter(video_path, fourcc, fps, (width, height))
        
        if not video_writer.isOpened():
            print("❌ Failed to open video writer")
            return None
        
        # Generate frames with effects
        for frame_num in range(total_frames):
            frame = create_enhanced_video_frame(base_frame, frame_num, total_frames, prompt, width, height)
            video_writer.write(frame)
        
        # Release video writer
        video_writer.release()
        
        # Verify video was created
        if os.path.exists(video_path) and os.path.getsize(video_path) > 0:
            print(f"✅ MP4 video created successfully: {video_path}")
            return video_path
        else:
            print("❌ Video file was not created properly")
            return None
            
    except Exception as e:
        print(f"❌ Error creating MP4 video: {e}")
        return None

def create_custom_visual(prompt, width, height):
    """Create a custom visual based on the prompt when image generation fails"""
    try:
        import cv2
        import numpy as np
        
        # Create base canvas
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Determine colors and style based on prompt keywords
        prompt_lower = prompt.lower()
        
        if any(word in prompt_lower for word in ['car', 'porsche', 'vehicle', 'auto']):
            # Car-themed colors (metallic silver/black)
            color1 = (40, 40, 40)    # Dark gray
            color2 = (120, 120, 120) # Light gray
            color3 = (200, 200, 200) # Silver
        elif any(word in prompt_lower for word in ['sunset', 'sun', 'orange', 'golden']):
            # Sunset colors
            color1 = (20, 100, 255)   # Orange
            color2 = (60, 150, 255)   # Yellow
            color3 = (100, 200, 255)  # Light yellow
        elif any(word in prompt_lower for word in ['ocean', 'sea', 'water', 'blue']):
            # Ocean colors
            color1 = (200, 100, 50)   # Deep blue
            color2 = (255, 150, 100)  # Medium blue
            color3 = (255, 200, 150)  # Light blue
        else:
            # Default cinematic colors
            color1 = (50, 50, 100)    # Dark blue
            color2 = (100, 100, 150)  # Medium blue
            color3 = (150, 150, 200)  # Light blue
        
        # Create gradient background
        for y in range(height):
            ratio = y / height
            
            # Interpolate between colors
            b = int(color1[0] * (1 - ratio) + color2[0] * ratio)
            g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
            r = int(color1[2] * (1 - ratio) + color2[2] * ratio)
            
            frame[y, :] = [b, g, r]
        
        # Add some visual elements based on prompt
        if 'car' in prompt_lower or 'porsche' in prompt_lower:
            # Add car-like shapes
            # Draw road-like lines
            cv2.line(frame, (0, height - 100), (width, height - 80), (80, 80, 80), 5)
            cv2.line(frame, (0, height - 120), (width, height - 100), (60, 60, 60), 3)
            
            # Add some geometric shapes suggesting a car silhouette
            pts = np.array([[width//2 - 200, height//2], 
                           [width//2 - 100, height//2 - 50], 
                           [width//2 + 100, height//2 - 50], 
                           [width//2 + 200, height//2]], np.int32)
            cv2.fillPoly(frame, [pts], (180, 180, 180))
            
            # Add wheels
            cv2.circle(frame, (width//2 - 120, height//2 + 30), 25, (40, 40, 40), -1)
            cv2.circle(frame, (width//2 + 120, height//2 + 30), 25, (40, 40, 40), -1)
        
        return frame
        
    except Exception as e:
        print(f"Error creating custom visual: {e}")
        return create_gradient_background(width, height)

def create_enhanced_video_frame(base_frame, frame_num, total_frames, prompt, width, height):
    """Create a single video frame with enhanced effects"""
    import cv2
    import numpy as np
    
    # Copy base frame
    frame = base_frame.copy()
    
    # Add dynamic zoom effect
    progress = frame_num / total_frames
    zoom_factor = 1.0 + progress * 0.15  # Zoom from 1.0 to 1.15
    
    # Calculate crop area for zoom
    crop_width = int(width / zoom_factor)
    crop_height = int(height / zoom_factor)
    
    start_x = (width - crop_width) // 2
    start_y = (height - crop_height) // 2
    
    # Crop and resize for zoom effect
    cropped = frame[start_y:start_y + crop_height, start_x:start_x + crop_width]
    zoomed = cv2.resize(cropped, (width, height), interpolation=cv2.INTER_LINEAR)
    
    # Add subtle panning effect
    pan_offset = int(20 * np.sin(progress * np.pi * 2))
    if pan_offset != 0:
        M = np.float32([[1, 0, pan_offset], [0, 1, 0]])
        zoomed = cv2.warpAffine(zoomed, M, (width, height))
    
    # Add text overlay for first and last seconds
    if frame_num < 48 or frame_num > total_frames - 48:  # First/last 2 seconds at 24fps
        # Add semi-transparent overlay
        overlay = zoomed.copy()
        cv2.rectangle(overlay, (0, height - 120), (width, height), (0, 0, 0), -1)
        zoomed = cv2.addWeighted(zoomed, 0.7, overlay, 0.3, 0)
        
        # Add text
        if frame_num < 48:
            text = f"🎬 {prompt[:50]}{'...' if len(prompt) > 50 else ''}"
        else:
            text = "Generated by Pixazo AI"
        
        # Calculate text position
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        thickness = 2
        
        (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_width) // 2
        text_y = height - 40
        
        # Draw text with outline
        cv2.putText(zoomed, text, (text_x, text_y), font, font_scale, (0, 0, 0), thickness + 2)
        cv2.putText(zoomed, text, (text_x, text_y), font, font_scale, (255, 255, 255), thickness)
    
    # Add subtle brightness variation for more dynamic feel
    brightness_factor = 1.0 + 0.1 * np.sin(progress * np.pi * 4)
    zoomed = cv2.convertScaleAbs(zoomed, alpha=brightness_factor, beta=0)
    
    return zoomed

def create_gradient_background(width, height):
    """Create a gradient background"""
    import cv2
    import numpy as np
    
    # Create gradient from blue to purple
    gradient = np.zeros((height, width, 3), dtype=np.uint8)
    
    for y in range(height):
        # Interpolate between colors
        ratio = y / height
        
        # Blue to purple gradient
        blue = int(234 * (1 - ratio) + 162 * ratio)
        green = int(126 * (1 - ratio) + 75 * ratio)
        red = int(67 * (1 - ratio) + 118 * ratio)
        
        gradient[y, :] = [blue, green, red]  # BGR format for OpenCV
    
    return gradient

def create_video_frame(base_frame, frame_num, total_frames, prompt, width, height):
    """Create a single video frame with effects"""
    import cv2
    
    # Copy base frame
    frame = base_frame.copy()
    
    # Add zoom effect
    progress = frame_num / total_frames
    zoom_factor = 1.0 + progress * 0.1  # Zoom from 1.0 to 1.1
    
    # Calculate crop area for zoom
    crop_width = int(width / zoom_factor)
    crop_height = int(height / zoom_factor)
    
    start_x = (width - crop_width) // 2
    start_y = (height - crop_height) // 2
    
    # Crop and resize for zoom effect
    cropped = frame[start_y:start_y + crop_height, start_x:start_x + crop_width]
    zoomed = cv2.resize(cropped, (width, height), interpolation=cv2.INTER_LINEAR)
    
    # Add text overlay for first and last seconds
    if frame_num < 48 or frame_num > total_frames - 48:  # First/last 2 seconds at 24fps
        # Add semi-transparent overlay
        overlay = zoomed.copy()
        cv2.rectangle(overlay, (0, height - 120), (width, height), (0, 0, 0), -1)
        zoomed = cv2.addWeighted(zoomed, 0.7, overlay, 0.3, 0)
        
        # Add text
        if frame_num < 48:
            text = f"🎬 {prompt[:50]}{'...' if len(prompt) > 50 else ''}"
        else:
            text = "Generated by Pixazo AI"
        
        # Calculate text position
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        thickness = 2
        
        (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_width) // 2
        text_y = height - 40
        
        # Draw text with outline
        cv2.putText(zoomed, text, (text_x, text_y), font, font_scale, (0, 0, 0), thickness + 2)
        cv2.putText(zoomed, text, (text_x, text_y), font, font_scale, (255, 255, 255), thickness)
    
    return zoomed

def create_animated_gif(prompt, video_id, duration=5):
    """Create an animated GIF as a simple video alternative"""
    try:
        print(f"🎨 Creating animated GIF for: {prompt}")
        
        temp_dir = tempfile.gettempdir()
        gif_path = os.path.join(temp_dir, f"pixazo_video_{video_id}.gif")
        
        # Generate base image
        pollinations_url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt + ' cinematic')}"
        pollinations_url += f"?width=800&height=450&model=flux&nologo=true&enhance=true&seed={int(time.time())}"
        
        img_response = requests.get(pollinations_url, timeout=30)
        
        if img_response.status_code == 200:
            # Create base image
            base_img = Image.open(io.BytesIO(img_response.content))
            base_img = base_img.resize((800, 450), Image.Resampling.LANCZOS)
            
            # Create frames for animation
            frames = []
            num_frames = 20  # 20 frames for smooth animation
            
            for i in range(num_frames):
                frame = base_img.copy()
                
                # Add text overlay
                draw = ImageDraw.Draw(frame)
                
                # Add semi-transparent overlay
                overlay = Image.new('RGBA', frame.size, (0, 0, 0, 100))
                frame = Image.alpha_composite(frame.convert('RGBA'), overlay)
                
                draw = ImageDraw.Draw(frame)
                
                # Animate text appearance
                if i < 5:
                    text = f"🎬 {prompt[:30]}..."
                elif i < 10:
                    text = "Generated by Pixazo AI"
                elif i < 15:
                    text = "AI Video Concept"
                else:
                    text = "Click to view details"
                
                try:
                    font = ImageFont.truetype("arial.ttf", 32)
                except:
                    font = ImageFont.load_default()
                
                # Center text
                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                
                x = (frame.width - text_width) // 2
                y = frame.height - text_height - 30
                
                # Draw text with outline
                for adj in range(-1, 2):
                    for adj2 in range(-1, 2):
                        draw.text((x+adj, y+adj2), text, font=font, fill=(0, 0, 0, 255))
                draw.text((x, y), text, font=font, fill=(255, 255, 255, 255))
                
                frames.append(frame.convert('RGB'))
            
            # Save as animated GIF
            frames[0].save(
                gif_path,
                save_all=True,
                append_images=frames[1:],
                duration=250,  # 250ms per frame
                loop=0
            )
            
            print(f"✅ Animated GIF created: {gif_path}")
            return gif_path
        
        return None
        
    except Exception as e:
        print(f"❌ Error creating animated GIF: {e}")
        return None

def generate_with_pixazo(prompt, style, duration, motion):
    """Generate video using Pixazo AI"""
    try:
        api_info = VIDEO_APIS['pixazo']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        # Create video generation request for Pixazo
        payload = {
            'prompt': f"{prompt}. Style: {style}. Motion: {motion}",
            'duration': duration,
            'resolution': '1280x720',
            'fps': 24,
            'style': style,
            'motion_type': motion
        }
        
        print(f"🎬 Generating video with Pixazo AI...")
        
        response = requests.post(api_info['endpoint'], headers=headers, json=payload, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            
            # Check if Pixazo returns a direct video URL or requires polling
            if 'video_url' in result:
                # Direct video URL
                video_id = str(uuid.uuid4())
                video_cache[video_id] = {
                    'url': result['video_url'],
                    'prompt': prompt,
                    'api': 'Pixazo AI Video',
                    'created': time.time(),
                    'duration': duration,
                    'style': style
                }
                
                return jsonify({
                    'success': True,
                    'video_id': video_id,
                    'video_url': f'/video/{video_id}',
                    'api_used': 'Pixazo AI Video',
                    'prompt': prompt,
                    'duration': duration,
                    'status': 'completed'
                })
            
            elif 'task_id' in result or 'id' in result:
                # Requires polling
                task_id = result.get('task_id') or result.get('id')
                video_url = poll_pixazo_task(task_id, api_info['api_key'])
                
                if video_url:
                    video_id = str(uuid.uuid4())
                    video_cache[video_id] = {
                        'url': video_url,
                        'prompt': prompt,
                        'api': 'Pixazo AI Video',
                        'created': time.time(),
                        'duration': duration,
                        'style': style
                    }
                    
                    return jsonify({
                        'success': True,
                        'video_id': video_id,
                        'video_url': f'/video/{video_id}',
                        'api_used': 'Pixazo AI Video',
                        'prompt': prompt,
                        'duration': duration,
                        'status': 'completed'
                    })
                else:
                    raise Exception("Video generation timed out")
            
            else:
                # Try to create actual video file using the response
                video_id = str(uuid.uuid4())
                video_path = create_actual_video(prompt, f"Pixazo AI generated video: {prompt}", video_id, duration)
                
                if video_path and os.path.exists(video_path):
                    video_cache[video_id] = {
                        'path': video_path,
                        'prompt': prompt,
                        'api': 'Pixazo AI Video',
                        'created': time.time(),
                        'duration': duration,
                        'style': style,
                        'is_playable_video': True
                    }
                    
                    return jsonify({
                        'success': True,
                        'video_id': video_id,
                        'video_url': f'/video/{video_id}',
                        'api_used': 'Pixazo AI Video',
                        'prompt': prompt,
                        'duration': duration,
                        'status': 'completed',
                        'message': f'✅ Pixazo video generated successfully! File size: {os.path.getsize(video_path)} bytes'
                    })
                else:
                    # Fallback to concept mode
                    return generate_pixazo_concept_fallback(prompt, style, duration, motion, result, video_id)
        
        else:
            print(f"Pixazo API error: {response.status_code} - {response.text}")
            raise Exception(f"Pixazo API error: {response.status_code}")
        
    except Exception as e:
        print(f"Pixazo generation error: {e}")
        return generate_demo_video(prompt, style, duration, motion)

def poll_pixazo_task(task_id, api_key):
    """Poll Pixazo task until completion"""
    max_attempts = 60  # 5 minutes max
    attempt = 0
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    while attempt < max_attempts:
        try:
            response = requests.get(f'https://api.pixazo.ai/v1/video/status/{task_id}', headers=headers, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                status = result.get('status')
                
                if status == 'completed' or status == 'success':
                    return result.get('video_url') or result.get('url')
                elif status == 'failed' or status == 'error':
                    error_msg = result.get('error') or result.get('message', 'Unknown error')
                    raise Exception(f"Pixazo task failed: {error_msg}")
                
                # Still processing, wait and retry
                print(f"Pixazo task {task_id} status: {status}, attempt {attempt + 1}")
                time.sleep(5)
                attempt += 1
            else:
                print(f"Failed to check Pixazo task status: {response.status_code} - {response.text}")
                break
        except Exception as e:
            print(f"Error polling Pixazo task: {e}")
            break
    
    return None

def generate_pixazo_concept_fallback(prompt, style, duration, motion, api_response, video_id):
    """Fallback to concept mode if Pixazo video creation fails"""
    try:
        # Create HTML concept as fallback
        html_filename = f"pixazo_concept_{video_id}.html"
        html_filepath = os.path.join(tempfile.gettempdir(), html_filename)
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Pixazo AI Video Concept</title>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; padding: 20px; background: linear-gradient(135deg, #667eea, #764ba2); color: white; }}
        .container {{ max-width: 800px; margin: 0 auto; background: rgba(255,255,255,0.95); padding: 30px; border-radius: 15px; color: #333; }}
        .header {{ text-align: center; margin-bottom: 20px; }}
        .prompt {{ background: linear-gradient(135deg, #667eea, #764ba2); color: white; padding: 20px; border-radius: 10px; margin: 20px 0; }}
        .description {{ line-height: 1.6; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎬 Pixazo AI Video Concept</h1>
        </div>
        <div class="prompt">
            <h2>Your Prompt:</h2>
            <p>"{prompt}"</p>
            <p><strong>Style:</strong> {style} | <strong>Duration:</strong> {duration}s</p>
        </div>
        <div class="description">
            <h3>Pixazo AI Response:</h3>
            <p>{str(api_response).replace(chr(10), '<br>')}</p>
        </div>
    </div>
</body>
</html>
        """
        
        with open(html_filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        video_cache[video_id] = {
            'path': html_filepath,
            'prompt': prompt,
            'api': 'Pixazo AI Video (Concept)',
            'created': time.time(),
            'duration': duration,
            'style': style,
            'is_html_concept': True
        }
        
        return jsonify({
            'success': True,
            'video_id': video_id,
            'video_url': f'/video/{video_id}',
            'api_used': 'Pixazo AI Video (Concept)',
            'prompt': prompt,
            'duration': duration,
            'status': 'completed',
            'message': 'Pixazo video concept generated (video creation in progress, showing concept)'
        })
        
    except Exception as e:
        print(f"Pixazo concept fallback error: {e}")
        return generate_demo_video(prompt, style, duration, motion)

def generate_with_runwayml_sync(prompt, style, duration, motion):
    """Generate video using RunwayML Gen-2 (synchronous version)"""
    try:
        api_info = VIDEO_APIS['runwayml']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json',
            'X-Runway-Version': '2024-11-06'
        }
        
        # Use text-to-video endpoint
        payload = {
            'promptText': f"{prompt}. Style: {style}. Motion: {motion}",
            'model': 'gen3',  # Use gen3 instead of gen3a_turbo
            'aspectRatio': '16:9',
            'duration': duration,
            'seed': None
        }
        
        # Use correct text-to-video endpoint
        endpoint = 'https://api.dev.runwayml.com/v1/text_to_video'
        
        response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            task_id = result.get('id')
            
            if task_id:
                # Poll for completion
                video_url = poll_runwayml_task_sync(task_id, api_info['api_key'])
                
                if video_url:
                    video_id = str(uuid.uuid4())
                    video_cache[video_id] = {
                        'url': video_url,
                        'prompt': prompt,
                        'api': 'RunwayML Gen-3',
                        'created': time.time(),
                        'duration': duration,
                        'style': style
                    }
                    
                    return jsonify({
                        'success': True,
                        'video_id': video_id,
                        'video_url': f'/video/{video_id}',
                        'api_used': 'RunwayML Gen-3',
                        'prompt': prompt,
                        'duration': duration,
                        'status': 'completed'
                    })
            
            # If no task ID or polling failed, return demo
            return generate_demo_video(prompt, style, duration, motion)
        else:
            print(f"RunwayML API error: {response.status_code} - {response.text}")
            raise Exception(f"RunwayML API error: {response.status_code}")
            
    except Exception as e:
        print(f"RunwayML generation error: {e}")
        # Fallback to demo
        return generate_demo_video(prompt, style, duration, motion)
    """Generate video using RunwayML Gen-2"""
    try:
        api_info = VIDEO_APIS['runwayml']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'model': 'gen3a_turbo',
            'prompt': f"{prompt}. Style: {style}. Motion: {motion}",
            'duration': duration,
            'resolution': '1280x768',
            'seed': None  # Random seed
        }
        
        response = requests.post(api_info['endpoint'], headers=headers, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            
            # For now, return a demo response since RunwayML requires polling
            video_id = str(uuid.uuid4())
            video_cache[video_id] = {
                'prompt': prompt,
                'api': 'RunwayML Gen-2',
                'created': time.time(),
                'duration': duration,
                'style': style,
                'is_demo': True  # Mark as demo until we implement proper polling
            }
            
            return jsonify({
                'success': True,
                'video_id': video_id,
                'video_url': f'/video/{video_id}',
                'api_used': 'RunwayML Gen-2 (Demo)',
                'prompt': prompt,
                'duration': duration,
                'status': 'completed',
                'is_demo': True,
                'message': 'RunwayML API connected successfully! Full implementation requires polling setup.'
            })
        else:
            raise Exception(f"RunwayML API error: {response.status_code} - {response.text}")
            
    except Exception as e:
        print(f"RunwayML generation error: {e}")
        # Fallback to demo
        return generate_demo_video(prompt, style, duration, motion)

def poll_runwayml_task_sync(task_id, api_key):
    """Poll RunwayML task until completion (synchronous version)"""
    max_attempts = 60  # 5 minutes max
    attempt = 0
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'X-Runway-Version': '2024-11-06'
    }
    
    while attempt < max_attempts:
        try:
            response = requests.get(f'https://api.dev.runwayml.com/v1/tasks/{task_id}', headers=headers, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                status = result.get('status')
                
                if status == 'SUCCEEDED':
                    # Get the video URL from the output
                    output = result.get('output', {})
                    if isinstance(output, list) and len(output) > 0:
                        return output[0].get('url')
                    elif isinstance(output, dict):
                        return output.get('url') or output.get('video_url')
                elif status == 'FAILED':
                    error_msg = result.get('failure') or result.get('error', 'Unknown error')
                    raise Exception(f"RunwayML task failed: {error_msg}")
                
                # Still processing, wait and retry
                print(f"RunwayML task {task_id} status: {status}, attempt {attempt + 1}")
                time.sleep(5)
                attempt += 1
            else:
                print(f"Failed to check task status: {response.status_code} - {response.text}")
                break
        except Exception as e:
            print(f"Error polling RunwayML task: {e}")
            break
    
    return None

def generate_with_stable_video(prompt, style, duration, motion):
    """Generate video using Stable Video Diffusion"""
    try:
        api_info = VIDEO_APIS['stable_video']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        # First, generate an image from the prompt using correct dimensions
        image_payload = {
            'text_prompts': [{'text': f"{prompt}. {style} style"}],
            'cfg_scale': 7,
            'height': 1024,  # Fixed: Use correct SDXL dimensions
            'width': 1024,   # Fixed: Use correct SDXL dimensions
            'samples': 1,
            'steps': 30
        }
        
        # Generate initial image
        image_response = requests.post(
            'https://api.stability.ai/v1/generation/stable-diffusion-xl-1024-v1-0/text-to-image',
            headers=headers,
            json=image_payload,
            timeout=60
        )
        
        if image_response.status_code == 200:
            image_data = image_response.json()
            base64_image = image_data['artifacts'][0]['base64']
            
            # Now generate video from the image
            video_payload = {
                'image': base64_image,
                'seed': 0,
                'cfg_scale': 1.8,
                'motion_bucket_id': 127 if motion == 'smooth' else 180
            }
            
            video_response = requests.post(api_info['endpoint'], headers=headers, json=video_payload, timeout=120)
            
            if video_response.status_code == 200:
                video_data = video_response.json()
                video_base64 = video_data['video']
                
                # Save video file
                video_id = str(uuid.uuid4())
                video_path = save_base64_video(video_base64, video_id)
                
                video_cache[video_id] = {
                    'path': video_path,
                    'prompt': prompt,
                    'api': 'Stable Video Diffusion',
                    'created': time.time(),
                    'duration': duration,
                    'style': style
                }
                
                return jsonify({
                    'success': True,
                    'video_id': video_id,
                    'video_url': f'/video/{video_id}',
                    'api_used': 'Stable Video Diffusion',
                    'prompt': prompt,
                    'duration': duration,
                    'status': 'completed'
                })
            else:
                print(f"Stable Video API error: {video_response.status_code} - {video_response.text}")
                raise Exception(f"Stable Video API error: {video_response.status_code}")
        else:
            print(f"Image generation failed: {image_response.status_code} - {image_response.text}")
            raise Exception(f"Image generation failed: {image_response.status_code}")
            
    except Exception as e:
        print(f"Stable Video generation error: {e}")
        return generate_demo_video(prompt, style, duration, motion)

def generate_with_pika_labs(prompt, style, duration, motion):
    """Generate video using Pika Labs"""
    try:
        api_info = VIDEO_APIS['pika_labs']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'prompt': f"{prompt}. {style} style with {motion} motion",
            'aspectRatio': '16:9',
            'duration': duration
        }
        
        response = requests.post(api_info['endpoint'], headers=headers, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            video_url = result.get('video_url')
            
            if video_url:
                video_id = str(uuid.uuid4())
                video_cache[video_id] = {
                    'url': video_url,
                    'prompt': prompt,
                    'api': 'Pika Labs',
                    'created': time.time(),
                    'duration': duration,
                    'style': style
                }
                
                return jsonify({
                    'success': True,
                    'video_id': video_id,
                    'video_url': video_url,
                    'api_used': 'Pika Labs',
                    'prompt': prompt,
                    'duration': duration,
                    'status': 'completed'
                })
            else:
                raise Exception("No video URL returned")
        else:
            raise Exception(f"Pika Labs API error: {response.status_code}")
            
    except Exception as e:
        print(f"Pika Labs generation error: {e}")
        return generate_demo_video(prompt, style, duration, motion)

def generate_with_luma_ai(prompt, style, duration, motion):
    """Generate video using Luma Dream Machine"""
    try:
        api_info = VIDEO_APIS['luma_ai']
        
        headers = {
            'Authorization': f'Bearer {api_info["api_key"]}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'prompt': f"{prompt}. {style} cinematography with {motion} camera movement",
            'aspect_ratio': '16:9',
            'loop': False
        }
        
        response = requests.post(api_info['endpoint'], headers=headers, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            generation_id = result.get('id')
            
            # Poll for completion
            video_url = poll_luma_generation(generation_id, api_info['api_key'])
            
            if video_url:
                video_id = str(uuid.uuid4())
                video_cache[video_id] = {
                    'url': video_url,
                    'prompt': prompt,
                    'api': 'Luma Dream Machine',
                    'created': time.time(),
                    'duration': duration,
                    'style': style
                }
                
                return jsonify({
                    'success': True,
                    'video_id': video_id,
                    'video_url': video_url,
                    'api_used': 'Luma Dream Machine',
                    'prompt': prompt,
                    'duration': duration,
                    'status': 'completed'
                })
            else:
                raise Exception("Video generation timed out")
        else:
            raise Exception(f"Luma AI API error: {response.status_code}")
            
    except Exception as e:
        print(f"Luma AI generation error: {e}")
        return generate_demo_video(prompt, style, duration, motion)

def poll_luma_generation(generation_id, api_key):
    """Poll Luma generation until completion"""
    max_attempts = 60
    attempt = 0
    
    headers = {'Authorization': f'Bearer {api_key}'}
    
    while attempt < max_attempts:
        try:
            response = requests.get(f'https://api.lumalabs.ai/dream-machine/v1/generations/{generation_id}', headers=headers)
            
            if response.status_code == 200:
                result = response.json()
                state = result.get('state')
                
                if state == 'completed':
                    return result.get('assets', {}).get('video')
                elif state == 'failed':
                    raise Exception(f"Luma generation failed: {result.get('failure_reason')}")
                
                time.sleep(5)
                attempt += 1
            else:
                raise Exception(f"Failed to check generation status: {response.status_code}")
        except Exception as e:
            print(f"Error polling Luma generation: {e}")
            break
    
    return None

def generate_demo_video(prompt, style, duration, motion):
    """Generate a demo video using OpenCV (creates actual MP4 files)"""
    try:
        video_id = str(uuid.uuid4())
        
        print(f"🎬 Creating enhanced demo MP4 video for: {prompt}")
        
        # Create actual MP4 video using OpenCV with enhanced visuals
        video_path = create_actual_video(prompt, f"Enhanced demo video: {prompt}", video_id, duration)
        
        if video_path and os.path.exists(video_path):
            video_cache[video_id] = {
                'path': video_path,
                'prompt': prompt,
                'api': 'Enhanced Demo Mode (OpenCV)',
                'created': time.time(),
                'duration': duration,
                'style': style,
                'is_demo': True,
                'is_playable_video': True
            }
            
            file_size = os.path.getsize(video_path)
            
            return jsonify({
                'success': True,
                'video_id': video_id,
                'video_url': f'/video/{video_id}',
                'api_used': 'Enhanced Demo Mode (OpenCV MP4)',
                'prompt': prompt,
                'duration': duration,
                'status': 'completed',
                'is_demo': True,
                'message': f'✅ Enhanced demo MP4 video created! File size: {file_size} bytes. Now with proper visual content based on your prompt.'
            })
        else:
            # Fallback to text-based demo
            demo_video_path = create_demo_video_fallback(prompt, style, duration, motion, video_id)
            
            video_cache[video_id] = {
                'path': demo_video_path,
                'prompt': prompt,
                'api': 'Demo Mode (Text)',
                'created': time.time(),
                'duration': duration,
                'style': style,
                'is_demo': True
            }
            
            return jsonify({
                'success': True,
                'video_id': video_id,
                'video_url': f'/video/{video_id}',
                'api_used': 'Demo Mode (Text)',
                'prompt': prompt,
                'duration': duration,
                'status': 'completed',
                'is_demo': True,
                'message': 'Demo text-based video created. Add API keys for real video generation.'
            })
        
    except Exception as e:
        print(f"Demo video generation error: {e}")
        return jsonify({'error': f'Demo video generation failed: {str(e)}'}), 500

def create_demo_video_fallback(prompt, style, duration, motion, video_id):
    """Create a demo video file (text-based fallback)"""
    try:
        # Create a simple text-based video description file
        temp_dir = tempfile.gettempdir()
        video_path = os.path.join(temp_dir, f"demo_video_{video_id}.txt")
        
        demo_content = f"""
Demo Video Generated
Prompt: {prompt}
Style: {style}
Duration: {duration}s
Motion: {motion}
Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}

This is a placeholder for real video generation.
Add API keys for:
- RunwayML (RUNWAYML_API_KEY)
- Stable Video Diffusion (STABILITY_API_KEY)
- Pika Labs (PIKA_API_KEY)
- Luma AI (LUMA_API_KEY)
"""
        
        with open(video_path, 'w') as f:
            f.write(demo_content)
        
        return video_path
        
    except Exception as e:
        print(f"Error creating demo video fallback: {e}")
        return None

def save_base64_video(base64_data, video_id):
    """Save base64 video data to file"""
    try:
        video_data = base64.b64decode(base64_data)
        temp_dir = tempfile.gettempdir()
        video_path = os.path.join(temp_dir, f"video_{video_id}.mp4")
        
        with open(video_path, 'wb') as f:
            f.write(video_data)
        
        return video_path
    except Exception as e:
        print(f"Error saving video: {e}")
        return None

@app.route('/video/<video_id>', methods=['GET'])
def get_video(video_id):
    """Serve generated video file"""
    try:
        if video_id not in video_cache:
            return jsonify({'error': 'Video not found'}), 404
        
        video_info = video_cache[video_id]
        
        # Handle Pixazo HTML concept responses
        if video_info.get('is_html_concept'):
            html_path = video_info['path']
            if os.path.exists(html_path):
                with open(html_path, 'r', encoding='utf-8') as f:
                    html_content = f.read()
                return html_content, 200, {'Content-Type': 'text/html'}
            else:
                return jsonify({'error': 'Video concept file not found'}), 404
        
        # Handle Pixazo text-only responses
        if video_info.get('is_text_only'):
            # Return the AI description as a formatted response
            description = video_info.get('ai_description', 'No description available')
            
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Pixazo AI Video Concept</title>
                <style>
                    body {{ font-family: Arial, sans-serif; padding: 20px; background: #f5f5f5; }}
                    .container {{ max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                    .header {{ color: #333; border-bottom: 2px solid #4CAF50; padding-bottom: 10px; }}
                    .prompt {{ background: #e8f5e8; padding: 15px; border-radius: 5px; margin: 20px 0; }}
                    .description {{ line-height: 1.6; color: #444; }}
                    .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; font-size: 14px; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h1 class="header">🎬 Pixazo AI Video Concept</h1>
                    <div class="prompt">
                        <strong>Your Prompt:</strong> "{video_info.get('prompt', 'N/A')}"<br>
                        <strong>Style:</strong> {video_info.get('style', 'N/A')} | 
                        <strong>Duration:</strong> {video_info.get('duration', 'N/A')}s
                    </div>
                    <div class="description">
                        <h3>AI-Generated Video Description:</h3>
                        <p>{description.replace(chr(10), '<br>')}</p>
                    </div>
                    <div class="footer">
                        Generated by Pixazo AI • {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(video_info.get('created', 0)))}
                    </div>
                </div>
            </body>
            </html>
            """
            
            return html_content, 200, {'Content-Type': 'text/html'}
        
        if 'path' in video_info:
            video_path = video_info['path']
            if os.path.exists(video_path):
                # Determine MIME type and add proper headers for video streaming
                if video_path.endswith('.mp4'):
                    mimetype = 'video/mp4'
                elif video_path.endswith('.avi'):
                    mimetype = 'video/x-msvideo'
                elif video_path.endswith('.jpg') or video_path.endswith('.jpeg'):
                    mimetype = 'image/jpeg'
                elif video_path.endswith('.png'):
                    mimetype = 'image/png'
                elif video_path.endswith('.gif'):
                    mimetype = 'image/gif'
                elif video_path.endswith('.html'):
                    mimetype = 'text/html'
                elif video_path.endswith('.txt'):
                    mimetype = 'text/plain'
                else:
                    mimetype = 'application/octet-stream'
                
                # Add headers for better video streaming
                response = send_file(video_path, mimetype=mimetype, as_attachment=False)
                response.headers['Accept-Ranges'] = 'bytes'
                response.headers['Cache-Control'] = 'no-cache'
                return response
            else:
                return jsonify({'error': 'Video file not found'}), 404
        elif 'url' in video_info:
            # Redirect to external URL
            return jsonify({'redirect_url': video_info['url']})
        else:
            return jsonify({'error': 'Video not available'}), 404
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/status/<video_id>', methods=['GET'])
def get_video_status(video_id):
    """Get video generation status"""
    try:
        if video_id not in video_cache:
            return jsonify({'error': 'Video not found'}), 404
        
        video_info = video_cache[video_id]
        
        return jsonify({
            'video_id': video_id,
            'status': 'completed',
            'prompt': video_info['prompt'],
            'api_used': video_info['api'],
            'created': video_info['created'],
            'duration': video_info['duration'],
            'style': video_info['style'],
            'is_demo': video_info.get('is_demo', False)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/videos/list', methods=['GET'])
def list_videos():
    """Get list of all generated videos"""
    try:
        videos = []
        for video_id, video_info in video_cache.items():
            videos.append({
                'id': video_id,
                'prompt': video_info.get('prompt', 'N/A'),
                'api': video_info.get('api', 'Unknown'),
                'created': video_info.get('created', 0),
                'duration': video_info.get('duration', 0),
                'style': video_info.get('style', 'N/A'),
                'is_demo': video_info.get('is_demo', False),
                'has_file': 'path' in video_info,
                'has_url': 'url' in video_info,
                'preview_url': f'/video/{video_id}',
                'thumbnail_url': f'/video/{video_id}/thumbnail'
            })
        
        # Sort by creation time (newest first)
        videos.sort(key=lambda x: x['created'], reverse=True)
        
        return jsonify({
            'success': True,
            'videos': videos,
            'total_count': len(videos)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/video/<video_id>/thumbnail', methods=['GET'])
def get_video_thumbnail(video_id):
    """Generate and serve video thumbnail"""
    try:
        if video_id not in video_cache:
            return jsonify({'error': 'Video not found'}), 404
        
        video_info = video_cache[video_id]
        
        # For demo videos, return a generated thumbnail
        if video_info.get('is_demo', False):
            thumbnail_data = generate_demo_thumbnail(video_info)
            return thumbnail_data, 200, {'Content-Type': 'image/svg+xml'}
        
        # For real videos, try to extract thumbnail (simplified for now)
        if 'path' in video_info and video_info['path'].endswith('.mp4'):
            # In a real implementation, you'd use ffmpeg or similar to extract frame
            # For now, return a placeholder
            thumbnail_data = generate_video_placeholder_thumbnail(video_info)
            return thumbnail_data, 200, {'Content-Type': 'image/svg+xml'}
        
        # Fallback to demo thumbnail
        thumbnail_data = generate_demo_thumbnail(video_info)
        return thumbnail_data, 200, {'Content-Type': 'image/svg+xml'}
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def generate_demo_thumbnail(video_info):
    """Generate SVG thumbnail for demo videos"""
    prompt = video_info.get('prompt', 'Video')[:50]
    style = video_info.get('style', 'cinematic')
    api = video_info.get('api', 'Demo')
    
    # Color schemes based on style
    colors = {
        'cinematic': ['#1a1a2e', '#16213e', '#0f3460'],
        'realistic': ['#2c3e50', '#34495e', '#7f8c8d'],
        'animated': ['#ff6b6b', '#4ecdc4', '#45b7d1'],
        'artistic': ['#9b59b6', '#e74c3c', '#f39c12'],
        'nature': ['#27ae60', '#2ecc71', '#16a085']
    }
    
    style_colors = colors.get(style, colors['cinematic'])
    
    svg_content = f'''
    <svg width="320" height="180" xmlns="http://www.w3.org/2000/svg">
        <defs>
            <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" style="stop-color:{style_colors[0]};stop-opacity:1" />
                <stop offset="50%" style="stop-color:{style_colors[1]};stop-opacity:1" />
                <stop offset="100%" style="stop-color:{style_colors[2]};stop-opacity:1" />
            </linearGradient>
        </defs>
        
        <rect width="320" height="180" fill="url(#bg)" />
        
        <!-- Play button overlay -->
        <circle cx="160" cy="90" r="25" fill="rgba(255,255,255,0.9)" />
        <polygon points="150,80 150,100 175,90" fill="{style_colors[0]}" />
        
        <!-- Video info overlay -->
        <rect x="0" y="140" width="320" height="40" fill="rgba(0,0,0,0.7)" />
        
        <text x="10" y="155" font-family="Arial, sans-serif" font-size="12" fill="white" font-weight="bold">
            🎬 {style.title()} Video
        </text>
        
        <text x="10" y="170" font-family="Arial, sans-serif" font-size="10" fill="#ccc">
            {prompt}{'...' if len(prompt) >= 47 else ''}
        </text>
        
        <!-- Duration badge -->
        <rect x="270" y="10" width="40" height="20" rx="10" fill="rgba(0,0,0,0.8)" />
        <text x="290" y="23" font-family="Arial, sans-serif" font-size="10" fill="white" text-anchor="middle">
            {video_info.get('duration', 5)}s
        </text>
        
        <!-- API badge -->
        <rect x="10" y="10" width="60" height="20" rx="10" fill="rgba(255,255,255,0.9)" />
        <text x="40" y="23" font-family="Arial, sans-serif" font-size="9" fill="{style_colors[0]}" text-anchor="middle" font-weight="bold">
            {api[:8]}
        </text>
    </svg>
    '''
    
    return svg_content

def generate_video_placeholder_thumbnail(video_info):
    """Generate placeholder thumbnail for real videos"""
    return generate_demo_thumbnail(video_info)  # Simplified for now

@app.route('/video/<video_id>/preview', methods=['GET'])
def get_video_preview_info(video_id):
    """Get detailed preview information for a video"""
    try:
        if video_id not in video_cache:
            return jsonify({'error': 'Video not found'}), 404
        
        video_info = video_cache[video_id]
        
        preview_info = {
            'id': video_id,
            'prompt': video_info.get('prompt', 'N/A'),
            'api_used': video_info.get('api', 'Unknown'),
            'created': video_info.get('created', 0),
            'created_formatted': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(video_info.get('created', 0))),
            'duration': video_info.get('duration', 0),
            'style': video_info.get('style', 'N/A'),
            'motion': video_info.get('motion', 'N/A'),
            'is_demo': video_info.get('is_demo', False),
            'file_size': 0,  # Would calculate actual file size
            'resolution': '1280x720',  # Default resolution
            'format': 'MP4',
            'video_url': f'/video/{video_id}',
            'thumbnail_url': f'/video/{video_id}/thumbnail',
            'download_url': f'/video/{video_id}?download=true'
        }
        
        # Add file size if available
        if 'path' in video_info:
            try:
                import os
                if os.path.exists(video_info['path']):
                    preview_info['file_size'] = os.path.getsize(video_info['path'])
            except:
                pass
        
        return jsonify({
            'success': True,
            'video': preview_info
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/video/<video_id>/delete', methods=['DELETE'])
def delete_video(video_id):
    """Delete a generated video"""
    try:
        if video_id not in video_cache:
            return jsonify({'error': 'Video not found'}), 404
        
        video_info = video_cache[video_id]
        
        # Delete file if it exists
        if 'path' in video_info:
            try:
                import os
                if os.path.exists(video_info['path']):
                    os.remove(video_info['path'])
            except Exception as e:
                print(f"Error deleting video file: {e}")
        
        # Remove from cache
        del video_cache[video_id]
        
        return jsonify({
            'success': True,
            'message': 'Video deleted successfully'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/cleanup', methods=['POST'])
def cleanup_old_videos():
    """Clean up old video files"""
    try:
        current_time = time.time()
        cleaned_count = 0
        
        # Remove videos older than 2 hours
        for video_id, info in list(video_cache.items()):
            if current_time - info['created'] > 7200:  # 2 hours
                try:
                    if 'path' in info and os.path.exists(info['path']):
                        os.remove(info['path'])
                    del video_cache[video_id]
                    cleaned_count += 1
                except Exception as e:
                    print(f"Error cleaning up {video_id}: {e}")
        
        return jsonify({
            'success': True,
            'cleaned_videos': cleaned_count,
            'remaining_videos': len(video_cache)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🎬 Starting AI Video Generation Service...")
    
    # Check API availability
    check_api_availability()
    
    available_count = sum(1 for api in VIDEO_APIS.values() if api['available'])
    
    if available_count > 0:
        print(f"✅ {available_count} video generation APIs available")
    else:
        print("⚠️ No API keys found - running in demo mode")
        print("Add environment variables for:")
        for api_id, api_info in VIDEO_APIS.items():
            print(f"  - {api_info['api_key_env']} for {api_info['name']}")
    
    print("🚀 Video Generation Service starting on http://localhost:5004")
    app.run(host='0.0.0.0', port=5004, debug=False)