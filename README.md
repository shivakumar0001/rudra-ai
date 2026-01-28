# Rudra AI - Advanced AI Assistant

Rudra AI is a powerful, modern web-based AI assistant built with Node.js and Google's Gemini AI API. Features smart offline responses, advanced image generation, video creation, voice chat, and an intelligent quota management system.

![AI Assistant](https://img.shields.io/badge/AI-Rudra%20AI-purple)
![AI Model](https://img.shields.io/badge/Powered%20by-Gemini%202.5%20Flash-green)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Deployment](https://img.shields.io/badge/Deploy-Ready-blue)

## ✨ Key Features

### 🧠 **Smart AI System**
- **Powered by Gemini 2.5 Flash** - Lightning-fast and intelligent responses
- **Smart Offline Responses** - Instant answers for common queries without API calls
- **Intelligent Quota Management** - Automatic API usage optimization
- **Context-Aware Conversations** - Maintains conversation flow and memory

### 🎨 **Creative Capabilities**
- **Real Image Generation** - Create stunning images using multiple AI services
- **Video Generation** - Generate videos from text descriptions
- **Voice Chat** - Natural voice input and output
- **File Analysis** - Upload and analyze images, documents, and text files

### 💡 **Advanced Interface**
- **Modern Chat Interface** - Professional sidebar with smart chat history
- **Responsive Design** - Perfect experience on desktop, tablet, and mobile
- **Theme Support** - Light and dark themes with smooth transitions
- **Real-time Features** - Live typing indicators and instant responses

### 🔧 **Smart Features**
- **Automated API Key Management** - Intelligent popup system for quota handling
- **Persistent Chat History** - SQLite database with conversation storage
- **Export Capabilities** - Download chat history and generated content
- **Statistics Dashboard** - Usage analytics and session data
- **Zero-Downtime Updates** - Hot-swap API keys without restart

## 🚀 Quick Start

### Prerequisites

- Node.js 16 or higher
- A Google AI API key (Gemini)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/rudra-ai.git
   cd rudra-ai
   ```

2. **Install dependencies:**
   ```bash
   npm install
   ```

3. **Set up your API key:**
   - Copy `.env.example` to `.env`
   - Get your Gemini API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Add your key to `.env`:
     ```
     GEMINI_API_KEY=your_api_key_here
     ```

4. **Start all services:**
   ```bash
   npm start
   # Or use the batch file on Windows:
   # start_all_services.bat
   ```

5. **Open your browser:**
   - Navigate to `http://localhost:3000`
   - Start chatting with Rudra AI!

## 🌐 Deployment

### Deploy to Vercel (Recommended)

1. **Push to GitHub:**
   ```bash
   git add .
   git commit -m "Deploy Rudra AI"
   git push origin main
   ```

2. **Deploy to Vercel:**
   - Visit [vercel.com](https://vercel.com)
   - Import your GitHub repository
   - Add environment variables in Vercel dashboard
   - Deploy with one click!

### Deploy to Railway

1. **Connect to Railway:**
   - Visit [railway.app](https://railway.app)
   - Connect your GitHub repository
   - Add environment variables
   - Deploy automatically

### Deploy to Render

1. **Create Web Service:**
   - Visit [render.com](https://render.com)
   - Create new web service from GitHub
   - Set build command: `npm install`
   - Set start command: `npm start`
   - Add environment variables

## 🛠️ Technology Stack

### Backend
- **Node.js & Express.js** - Server framework
- **SQLite Database** - Persistent storage
- **Google Gemini AI** - Core AI capabilities
- **Smart Offline System** - Quota-saving response system

### Frontend
- **Vanilla JavaScript** - No framework dependencies
- **Modern CSS3** - Gradients, animations, responsive design
- **Progressive Web App** - Installable and offline-capable

### AI Services
- **Gemini 2.5 Flash** - Primary AI model
- **Multiple Image APIs** - Pollinations, Stability AI, RunwayML
- **Video Generation** - Stability AI, RunwayML, Pika Labs
- **Voice Processing** - Web Speech API integration

## 📁 Project Structure

```
rudra-ai/
├── public/                 # Frontend files
│   ├── index.html         # Main interface
│   ├── clean-style.css    # Modern styling
│   ├── script-fixed.js    # Enhanced frontend logic
│   └── api-key-popup.js   # Smart API key management
├── services/              # Microservices
│   ├── voice_service.py   # Voice processing
│   ├── ai_features_service.py # AI features
│   ├── smart_image_service.py # Image generation
│   └── video_generation_service.py # Video creation
├── server.js              # Main Express server
├── database.js            # Database management
├── api_key_manager.js     # API key handling
├── smart_offline_responses.js # Offline response system
├── package.json           # Dependencies
└── README.md             # Documentation
```

## 🎯 API Endpoints

### Core Chat
- `POST /api/chat` - Send message and get AI response
- `GET /api/quota-status` - Check API quota status
- `POST /api/update-keys` - Update API keys with testing

### File Management
- `POST /api/upload` - Upload files for analysis
- `GET /uploads/:filename` - Serve uploaded files
- `GET /generated-images/:filename` - Serve generated images

### Advanced Features
- `POST /api/generate-image` - Generate images from text
- `POST /api/generate-video` - Create videos from descriptions
- `POST /api/voice-chat` - Voice input processing
- `GET /api/export/:sessionId` - Export conversation data

## 🧠 Smart Offline System

Rudra AI includes an intelligent offline response system that handles common queries without API calls:

### Instant Responses For:
- **Definitions** - "define AI", "what is machine learning"
- **Greetings** - "hello", "hi", "good morning"
- **Small Talk** - "how are you", "what can you do"
- **Tech Terms** - JavaScript, Python, HTML, CSS, and more

### Benefits:
- **Saves API Quota** - Reduces unnecessary API calls
- **Instant Responses** - No waiting for common queries
- **Better UX** - Seamless experience during quota limits
- **Smart Routing** - Automatically chooses best response method

## 🔑 API Key Management

### Intelligent Popup System:
- **Auto-Detection** - Monitors API quota status
- **Smart Popups** - Only shows when truly needed
- **Grace Periods** - Prevents popup loops
- **Live Testing** - Tests new keys before activation
- **Zero Downtime** - Updates keys without restart

### Quota Handling:
- **Valid Keys** - Shows helpful waiting messages in chat
- **Invalid Keys** - Prompts for new key entry
- **Expired Keys** - Automatic detection and replacement
- **Billing Issues** - Clear messaging for payment problems

## 📱 Mobile & Desktop

### Responsive Design:
- **Mobile First** - Optimized for touch interfaces
- **Desktop Enhanced** - Full feature set on larger screens
- **Tablet Friendly** - Perfect experience on all devices
- **PWA Ready** - Installable as native app

### Cross-Platform:
- **Windows** - Full compatibility with batch scripts
- **macOS** - Native terminal support
- **Linux** - Complete functionality
- **Cloud** - Deploy anywhere with Node.js support

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Google AI for the powerful Gemini API
- The open-source community for inspiration and tools
- All contributors who help make Rudra AI better

## 📞 Support

If you encounter any issues or have questions:

1. Check the [Issues](https://github.com/YOUR_USERNAME/rudra-ai/issues) page
2. Create a new issue with detailed information
3. Join our community discussions

---

**Rudra AI - Intelligent. Responsive. Reliable.**

*Made with ❤️ and advanced AI technology*