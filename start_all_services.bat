@echo off
echo 🚀 Starting AI Chatbot Pro - All Services
echo ==========================================
echo.

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found! Please install Python 3.7+ first.
    echo Download from: https://python.org
    pause
    exit /b 1
)

echo ✅ Python found

REM Install Python dependencies
echo 📦 Installing Python dependencies...
pip install -r requirements.txt
pip install -r video_requirements.txt
if errorlevel 1 (
    echo ❌ Failed to install Python dependencies
    pause
    exit /b 1
)

echo ✅ Dependencies installed

REM Start services in separate windows
echo 🎤 Starting Voice Service...
start "Voice Service" cmd /k "python voice_service.py"
timeout /t 2 /nobreak >nul

echo 🧠 Starting AI Features Service...
start "AI Features Service" cmd /k "python ai_features_service.py"
timeout /t 2 /nobreak >nul

echo 🎨 Starting Smart Image Service...
start "Smart Image Service" cmd /k "python smart_image_service.py"
timeout /t 2 /nobreak >nul

echo 🎬 Starting Video Generation Service...
start "Video Generation Service" cmd /k "python video_generation_service.py"
timeout /t 2 /nobreak >nul

echo 💬 Starting Main Chatbot...
start "Main Chatbot" cmd /k "npm start"
timeout /t 3 /nobreak >nul

echo.
echo 🎉 All services started!
echo.
echo 📋 Service URLs:
echo   • Main Chatbot:      http://localhost:3000
echo   • Voice Service:     http://localhost:5001
echo   • AI Features:       http://localhost:5002
echo   • Smart Images:      http://localhost:5003
echo   • Video Generation:  http://localhost:5004
echo.
echo 💡 Open your browser and go to: http://localhost:3000
echo.
echo 🎬 Video Generation APIs:
echo   Add these to .env file for real video generation:
echo   • RUNWAYML_API_KEY=your_key (RunwayML Gen-2)
echo   • STABILITY_API_KEY=your_key (Stable Video Diffusion)
echo   • PIKA_API_KEY=your_key (Pika Labs)
echo   • LUMA_API_KEY=your_key (Luma Dream Machine)
echo.
echo ⚠️  Keep all service windows open while using the chatbot
echo.
pause