#!/usr/bin/env python3
"""
Smart Image Generation Service
Advanced image generation with AI-powered enhancements
"""

import os
import sys
import json
import time
import random
import requests
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import io
import base64
from datetime import datetime
import sqlite3
import hashlib

app = Flask(__name__)
CORS(app)

# Configuration
IMAGES_DIR = 'generated_images'
DB_PATH = 'smart_images.db'

# Ensure directories exist
os.makedirs(IMAGES_DIR, exist_ok=True)

def init_database():
    """Initialize the smart images database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS generated_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            prompt TEXT,
            enhanced_prompt TEXT,
            style TEXT,
            mood TEXT,
            color_scheme TEXT,
            image_path TEXT,
            generation_method TEXT,
            quality_score REAL,
            user_rating INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS image_styles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            style_name TEXT UNIQUE,
            description TEXT,
            prompt_modifiers TEXT,
            color_palette TEXT,
            mood_tags TEXT
        )
    ''')
    
    # Insert default styles
    default_styles = [
        ('photorealistic', 'Ultra-realistic photography style', 'photorealistic, high resolution, detailed, professional photography', '#2C3E50,#34495E,#7F8C8D', 'professional,clean,modern'),
        ('artistic', 'Creative artistic interpretation', 'artistic, creative, expressive, painterly, stylized', '#E74C3C,#F39C12,#9B59B6', 'creative,expressive,vibrant'),
        ('minimalist', 'Clean and simple design', 'minimalist, clean, simple, elegant, modern design', '#ECF0F1,#BDC3C7,#95A5A6', 'calm,clean,elegant'),
        ('cyberpunk', 'Futuristic neon aesthetic', 'cyberpunk, neon, futuristic, sci-fi, digital art', '#E91E63,#00BCD4,#FF5722', 'futuristic,energetic,bold'),
        ('nature', 'Natural and organic feel', 'natural, organic, earthy, peaceful, serene', '#27AE60,#2ECC71,#16A085', 'peaceful,natural,calming'),
        ('vintage', 'Retro and nostalgic style', 'vintage, retro, nostalgic, classic, aged', '#D35400,#E67E22,#F39C12', 'nostalgic,warm,classic'),
        ('fantasy', 'Magical and fantastical', 'fantasy, magical, mystical, enchanted, dreamlike', '#8E44AD,#3498DB,#1ABC9C', 'magical,mysterious,dreamy'),
        ('abstract', 'Abstract and conceptual', 'abstract, conceptual, geometric, modern art', '#E74C3C,#F1C40F,#9B59B6', 'creative,bold,modern')
    ]
    
    for style in default_styles:
        cursor.execute('''
            INSERT OR IGNORE INTO image_styles 
            (style_name, description, prompt_modifiers, color_palette, mood_tags)
            VALUES (?, ?, ?, ?, ?)
        ''', style)
    
    conn.commit()
    conn.close()
    print("✅ Smart Images database initialized")

def enhance_prompt(original_prompt, style='photorealistic', mood='neutral', user_preferences=None):
    """Enhance the original prompt with AI-powered improvements"""
    try:
        # Get style modifiers
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('SELECT prompt_modifiers, color_palette FROM image_styles WHERE style_name = ?', (style,))
        style_data = cursor.fetchone()
        conn.close()
        
        style_modifiers = style_data[0] if style_data else 'high quality, detailed'
        color_palette = style_data[1] if style_data else '#2C3E50,#ECF0F1'
        
        # Mood-based enhancements
        mood_modifiers = {
            'happy': 'bright, cheerful, vibrant colors, uplifting',
            'sad': 'muted colors, melancholic, soft lighting, subdued',
            'energetic': 'dynamic, bold colors, high contrast, action',
            'calm': 'peaceful, soft colors, gentle lighting, serene',
            'mysterious': 'dark, atmospheric, dramatic lighting, shadows',
            'romantic': 'warm colors, soft focus, intimate, dreamy',
            'professional': 'clean, sharp, well-lit, corporate, modern'
        }
        
        mood_enhancement = mood_modifiers.get(mood, 'balanced lighting, natural colors')
        
        # Quality enhancers
        quality_terms = [
            'high resolution', '4K quality', 'professional photography',
            'sharp focus', 'detailed textures', 'perfect composition',
            'studio lighting', 'award-winning', 'masterpiece'
        ]
        
        # Combine enhancements
        enhanced_parts = [
            original_prompt,
            style_modifiers,
            mood_enhancement,
            random.choice(quality_terms)
        ]
        
        # Add user preference modifiers if available
        if user_preferences:
            if user_preferences.get('prefers_bright_colors'):
                enhanced_parts.append('vibrant colors, high saturation')
            if user_preferences.get('likes_nature'):
                enhanced_parts.append('natural elements, organic feel')
            if user_preferences.get('minimalist_style'):
                enhanced_parts.append('clean composition, minimal elements')
        
        enhanced_prompt = ', '.join(enhanced_parts)
        
        return {
            'enhanced_prompt': enhanced_prompt,
            'original_prompt': original_prompt,
            'style_applied': style,
            'mood_applied': mood,
            'quality_score': calculate_prompt_quality(enhanced_prompt)
        }
        
    except Exception as e:
        print(f"Prompt enhancement error: {e}")
        return {
            'enhanced_prompt': original_prompt,
            'original_prompt': original_prompt,
            'style_applied': style,
            'mood_applied': mood,
            'quality_score': 0.5
        }

def calculate_prompt_quality(prompt):
    """Calculate the quality score of a prompt"""
    try:
        quality_indicators = [
            'high resolution', '4k', 'detailed', 'professional',
            'sharp', 'clear', 'vibrant', 'realistic', 'artistic',
            'composition', 'lighting', 'texture', 'masterpiece'
        ]
        
        prompt_lower = prompt.lower()
        quality_count = sum(1 for indicator in quality_indicators if indicator in prompt_lower)
        
        # Base score + quality indicators
        base_score = 0.3
        quality_bonus = min(quality_count * 0.1, 0.7)
        
        return min(base_score + quality_bonus, 1.0)
        
    except Exception as e:
        return 0.5

def generate_smart_image(prompt, style='photorealistic', mood='neutral', size='512x512'):
    """Generate image using multiple methods with smart enhancements"""
    try:
        # Enhance the prompt
        enhancement = enhance_prompt(prompt, style, mood)
        enhanced_prompt = enhancement['enhanced_prompt']
        
        print(f"🎨 Generating image with enhanced prompt: {enhanced_prompt[:100]}...")
        
        # Try multiple generation methods
        image_url = None
        generation_method = None
        
        # Method 1: Pollinations AI with enhanced prompt
        try:
            clean_prompt = enhanced_prompt.replace(' ', '%20').replace(',', '%2C')
            pollinations_url = f"https://image.pollinations.ai/prompt/{clean_prompt}?width=512&height=512&nologo=true&seed={random.randint(1, 1000000)}"
            
            response = requests.head(pollinations_url, timeout=10)
            if response.status_code == 200:
                image_url = pollinations_url
                generation_method = 'pollinations_enhanced'
                print("✅ Pollinations AI successful")
        except Exception as e:
            print(f"❌ Pollinations AI failed: {e}")
        
        # Method 2: Create enhanced artistic image
        if not image_url:
            try:
                image_url = create_enhanced_artistic_image(prompt, style, mood, size)
                generation_method = 'enhanced_artistic'
                print("✅ Enhanced artistic generation successful")
            except Exception as e:
                print(f"❌ Enhanced artistic generation failed: {e}")
        
        # Method 3: Smart placeholder with style
        if not image_url:
            try:
                image_url = create_smart_placeholder(prompt, style, mood, size)
                generation_method = 'smart_placeholder'
                print("✅ Smart placeholder generation successful")
            except Exception as e:
                print(f"❌ Smart placeholder failed: {e}")
        
        return {
            'success': True,
            'image_url': image_url,
            'enhanced_prompt': enhanced_prompt,
            'original_prompt': prompt,
            'style': style,
            'mood': mood,
            'generation_method': generation_method,
            'quality_score': enhancement['quality_score']
        }
        
    except Exception as e:
        print(f"Smart image generation error: {e}")
        return {
            'success': False,
            'error': str(e),
            'fallback_url': create_error_placeholder(prompt)
        }

def create_enhanced_artistic_image(prompt, style, mood, size):
    """Create an enhanced artistic image using PIL"""
    try:
        width, height = map(int, size.split('x'))
        
        # Create base image
        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)
        
        # Style-based color schemes
        color_schemes = {
            'photorealistic': ['#2C3E50', '#34495E', '#ECF0F1', '#BDC3C7'],
            'artistic': ['#E74C3C', '#F39C12', '#9B59B6', '#3498DB'],
            'minimalist': ['#ECF0F1', '#BDC3C7', '#95A5A6', '#7F8C8D'],
            'cyberpunk': ['#E91E63', '#00BCD4', '#FF5722', '#9C27B0'],
            'nature': ['#27AE60', '#2ECC71', '#16A085', '#F39C12'],
            'vintage': ['#D35400', '#E67E22', '#F39C12', '#E74C3C'],
            'fantasy': ['#8E44AD', '#3498DB', '#1ABC9C', '#F1C40F'],
            'abstract': ['#E74C3C', '#F1C40F', '#9B59B6', '#3498DB']
        }
        
        colors = color_schemes.get(style, color_schemes['photorealistic'])
        
        # Create gradient background
        for y in range(height):
            color_ratio = y / height
            if color_ratio < 0.5:
                # Blend first two colors
                ratio = color_ratio * 2
                color = blend_colors(colors[0], colors[1], ratio)
            else:
                # Blend last two colors
                ratio = (color_ratio - 0.5) * 2
                color = blend_colors(colors[1], colors[2], ratio)
            
            draw.line([(0, y), (width, y)], fill=color)
        
        # Add artistic elements based on prompt keywords
        prompt_lower = prompt.lower()
        
        # Add shapes based on keywords
        if any(word in prompt_lower for word in ['circle', 'round', 'sphere', 'ball']):
            add_circles(draw, width, height, colors, style)
        elif any(word in prompt_lower for word in ['square', 'box', 'cube', 'building']):
            add_rectangles(draw, width, height, colors, style)
        elif any(word in prompt_lower for word in ['line', 'stripe', 'wave', 'flow']):
            add_waves(draw, width, height, colors, style)
        else:
            # Default: add mixed elements
            add_mixed_elements(draw, width, height, colors, style)
        
        # Add text overlay
        try:
            # Try to use a nice font, fall back to default
            font_size = max(16, width // 20)
            font = ImageFont.load_default()
            
            # Add title
            title = prompt[:30] + "..." if len(prompt) > 30 else prompt
            text_bbox = draw.textbbox((0, 0), title, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            
            text_x = (width - text_width) // 2
            text_y = height - text_height - 20
            
            # Add text shadow
            draw.text((text_x + 2, text_y + 2), title, fill='black', font=font)
            draw.text((text_x, text_y), title, fill='white', font=font)
            
        except Exception as e:
            print(f"Text overlay error: {e}")
        
        # Apply filters based on mood
        if mood == 'dreamy':
            img = img.filter(ImageFilter.GaussianBlur(radius=1))
        elif mood == 'sharp':
            img = img.filter(ImageFilter.SHARPEN)
        elif mood == 'vintage':
            enhancer = ImageEnhance.Color(img)
            img = enhancer.enhance(0.7)  # Reduce saturation
        
        # Save image
        timestamp = int(time.time())
        filename = f"enhanced_{timestamp}_{hash(prompt) % 10000}.png"
        filepath = os.path.join(IMAGES_DIR, filename)
        img.save(filepath, 'PNG', quality=95)
        
        return f"/generated_images/{filename}"
        
    except Exception as e:
        print(f"Enhanced artistic image creation error: {e}")
        raise

def blend_colors(color1, color2, ratio):
    """Blend two hex colors"""
    try:
        # Convert hex to RGB
        c1 = tuple(int(color1[i:i+2], 16) for i in (1, 3, 5))
        c2 = tuple(int(color2[i:i+2], 16) for i in (1, 3, 5))
        
        # Blend
        blended = tuple(int(c1[i] * (1 - ratio) + c2[i] * ratio) for i in range(3))
        
        return blended
    except:
        return (128, 128, 128)  # Gray fallback

def add_circles(draw, width, height, colors, style):
    """Add circular elements"""
    num_circles = random.randint(3, 8)
    for _ in range(num_circles):
        x = random.randint(0, width)
        y = random.randint(0, height)
        radius = random.randint(20, min(width, height) // 4)
        color = random.choice(colors)
        
        # Convert hex to RGB
        rgb_color = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        alpha = random.randint(50, 150)
        
        draw.ellipse([x-radius, y-radius, x+radius, y+radius], 
                    fill=rgb_color + (alpha,) if len(rgb_color) == 3 else rgb_color)

def add_rectangles(draw, width, height, colors, style):
    """Add rectangular elements"""
    num_rects = random.randint(2, 6)
    for _ in range(num_rects):
        x1 = random.randint(0, width // 2)
        y1 = random.randint(0, height // 2)
        x2 = random.randint(x1, width)
        y2 = random.randint(y1, height)
        color = random.choice(colors)
        
        rgb_color = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        draw.rectangle([x1, y1, x2, y2], fill=rgb_color)

def add_waves(draw, width, height, colors, style):
    """Add wave-like elements"""
    import math
    
    num_waves = random.randint(2, 5)
    for _ in range(num_waves):
        points = []
        amplitude = random.randint(20, height // 4)
        frequency = random.uniform(0.01, 0.05)
        y_offset = random.randint(0, height)
        
        for x in range(0, width, 5):
            y = y_offset + amplitude * math.sin(frequency * x)
            points.append((x, y))
        
        if len(points) > 1:
            color = random.choice(colors)
            rgb_color = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
            
            for i in range(len(points) - 1):
                draw.line([points[i], points[i+1]], fill=rgb_color, width=3)

def add_mixed_elements(draw, width, height, colors, style):
    """Add mixed artistic elements"""
    # Combine different elements
    add_circles(draw, width, height, colors[:2], style)
    add_waves(draw, width, height, colors[2:], style)

def create_smart_placeholder(prompt, style, mood, size):
    """Create a smart placeholder with enhanced styling"""
    try:
        width, height = map(int, size.split('x'))
        
        # Create more sophisticated placeholder
        img = Image.new('RGB', (width, height), color='#2C3E50')
        draw = ImageDraw.Draw(img)
        
        # Style-based backgrounds
        if style == 'cyberpunk':
            # Neon grid pattern
            for i in range(0, width, 40):
                draw.line([(i, 0), (i, height)], fill='#00BCD4', width=1)
            for i in range(0, height, 40):
                draw.line([(0, i), (width, i)], fill='#E91E63', width=1)
        
        elif style == 'nature':
            # Organic patterns
            import math
            for i in range(20):
                x = random.randint(0, width)
                y = random.randint(0, height)
                radius = random.randint(5, 30)
                draw.ellipse([x-radius, y-radius, x+radius, y+radius], 
                           fill='#27AE60', outline='#2ECC71')
        
        # Add enhanced text
        font = ImageFont.load_default()
        
        # Main title
        title = "🎨 AI Generated"
        title_bbox = draw.textbbox((0, 0), title, font=font)
        title_width = title_bbox[2] - title_bbox[0]
        draw.text(((width - title_width) // 2, height // 3), title, fill='white', font=font)
        
        # Prompt text
        prompt_text = prompt[:50] + "..." if len(prompt) > 50 else prompt
        prompt_bbox = draw.textbbox((0, 0), prompt_text, font=font)
        prompt_width = prompt_bbox[2] - prompt_bbox[0]
        draw.text(((width - prompt_width) // 2, height // 2), f'"{prompt_text}"', fill='#ECF0F1', font=font)
        
        # Style and mood info
        info_text = f"Style: {style.title()} • Mood: {mood.title()}"
        info_bbox = draw.textbbox((0, 0), info_text, font=font)
        info_width = info_bbox[2] - info_bbox[0]
        draw.text(((width - info_width) // 2, height * 2 // 3), info_text, fill='#BDC3C7', font=font)
        
        # Save
        timestamp = int(time.time())
        filename = f"smart_placeholder_{timestamp}.png"
        filepath = os.path.join(IMAGES_DIR, filename)
        img.save(filepath, 'PNG')
        
        return f"/generated_images/{filename}"
        
    except Exception as e:
        print(f"Smart placeholder creation error: {e}")
        raise

def create_error_placeholder(prompt):
    """Create error placeholder image"""
    try:
        img = Image.new('RGB', (400, 300), color='#E74C3C')
        draw = ImageDraw.Draw(img)
        
        font = ImageFont.load_default()
        
        error_text = "⚠️ Generation Error"
        draw.text((150, 130), error_text, fill='white', font=font)
        
        prompt_text = prompt[:30] + "..." if len(prompt) > 30 else prompt
        draw.text((50, 160), f'Prompt: "{prompt_text}"', fill='#ECF0F1', font=font)
        
        timestamp = int(time.time())
        filename = f"error_{timestamp}.png"
        filepath = os.path.join(IMAGES_DIR, filename)
        img.save(filepath, 'PNG')
        
        return f"/generated_images/{filename}"
        
    except Exception as e:
        return None

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'service': 'Smart Image Generation Service',
        'features': ['enhanced_prompts', 'style_application', 'mood_enhancement', 'quality_optimization']
    })

@app.route('/generate', methods=['POST'])
def generate_image():
    """Generate enhanced image"""
    try:
        data = request.get_json()
        
        prompt = data.get('prompt', '')
        style = data.get('style', 'photorealistic')
        mood = data.get('mood', 'neutral')
        size = data.get('size', '512x512')
        user_id = data.get('user_id', 'anonymous')
        
        if not prompt:
            return jsonify({'error': 'Prompt is required'}), 400
        
        # Generate image
        result = generate_smart_image(prompt, style, mood, size)
        
        if result['success']:
            # Store in database
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO generated_images 
                (user_id, prompt, enhanced_prompt, style, mood, image_path, generation_method, quality_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id,
                prompt,
                result['enhanced_prompt'],
                style,
                mood,
                result['image_url'],
                result['generation_method'],
                result['quality_score']
            ))
            
            conn.commit()
            conn.close()
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/styles', methods=['GET'])
def get_styles():
    """Get available image styles"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('SELECT style_name, description, mood_tags FROM image_styles')
        styles = cursor.fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'styles': [
                {
                    'name': style[0],
                    'description': style[1],
                    'moods': style[2].split(',') if style[2] else []
                }
                for style in styles
            ]
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/enhance-prompt', methods=['POST'])
def enhance_prompt_endpoint():
    """Enhance a prompt with AI improvements"""
    try:
        data = request.get_json()
        
        prompt = data.get('prompt', '')
        style = data.get('style', 'photorealistic')
        mood = data.get('mood', 'neutral')
        
        if not prompt:
            return jsonify({'error': 'Prompt is required'}), 400
        
        enhancement = enhance_prompt(prompt, style, mood)
        
        return jsonify({
            'success': True,
            'enhancement': enhancement
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🎨 Starting Smart Image Generation Service...")
    
    # Initialize database
    init_database()
    
    print("🚀 Smart Image service starting on http://localhost:5003")
    print("🎯 Enhanced features:")
    print("   • AI-Enhanced Prompts")
    print("   • Style-Based Generation")
    print("   • Mood-Aware Creation")
    print("   • Quality Optimization")
    print("   • Artistic Enhancements")
    
    app.run(
        host='0.0.0.0',
        port=5003,
        debug=False,
        threaded=True
    )