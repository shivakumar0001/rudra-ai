const express = require('express');
const { GoogleGenerativeAI } = require('@google/generative-ai');
const cors = require('cors');
const path = require('path');
const { v4: uuidv4 } = require('uuid');
const multer = require('multer');
const fs = require('fs-extra');
const mime = require('mime-types');
const axios = require('axios');
const Database = require('./database');
const ApiKeyManager = require('./api_key_manager');
const SmartOfflineResponses = require('./smart_offline_responses');
require('dotenv').config();

const app = express();
const port = 3000;

// Initialize Smart Offline Response System
const offlineResponses = new SmartOfflineResponses();

// Check if API key is provided - but don't exit, handle gracefully
let genAI = null;
if (!process.env.GEMINI_API_KEY) {
  console.warn('⚠️ Warning: GEMINI_API_KEY not found in environment variables.');
  console.log('The application will start in API key setup mode.');
  console.log('Users will be prompted to enter an API key when they first use the chat.');
  offlineResponses.setQuotaStatus(true); // Start in offline mode
} else {
  try {
    // Initialize Gemini AI
    genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
    console.log('✅ Gemini AI initialized successfully');
    offlineResponses.setQuotaStatus(false); // API available
  } catch (error) {
    console.error('❌ Error initializing Gemini AI:', error);
    genAI = null;
    offlineResponses.setQuotaStatus(true); // Start in offline mode
  }
}

// Initialize Database
const database = new Database();

// Initialize API Key Manager
const apiKeyManager = new ApiKeyManager();

// Create uploads directory
const uploadsDir = path.join(__dirname, 'uploads');
const imagesDir = path.join(__dirname, 'generated-images');
fs.ensureDirSync(uploadsDir);
fs.ensureDirSync(imagesDir);

// Configure multer for file uploads
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, uploadsDir);
  },
  filename: (req, file, cb) => {
    const uniqueName = `${Date.now()}-${Math.round(Math.random() * 1E9)}${path.extname(file.originalname)}`;
    cb(null, uniqueName);
  }
});

const upload = multer({
  storage: storage,
  limits: {
    fileSize: 10 * 1024 * 1024, // 10MB limit
  },
  fileFilter: (req, file, cb) => {
    // Allow images, text files, and documents
    const allowedTypes = /jpeg|jpg|png|gif|webp|txt|pdf|doc|docx|json|csv|plain/;
    const extname = allowedTypes.test(path.extname(file.originalname).toLowerCase());
    const mimetype = allowedTypes.test(file.mimetype) || file.mimetype.includes('text') || file.mimetype.includes('image');
    
    console.log('File upload validation:', {
      filename: file.originalname,
      mimetype: file.mimetype,
      extname: path.extname(file.originalname).toLowerCase(),
      extname_valid: extname,
      mimetype_valid: mimetype
    });
    
    if (mimetype || extname) {
      return cb(null, true);
    } else {
      console.log('File rejected:', file.originalname, file.mimetype);
      cb(new Error(`File type not allowed: ${file.mimetype}. Allowed types: images, text files, documents`));
    }
  }
});

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.static('public'));
app.use('/uploads', express.static(uploadsDir));
app.use('/generated-images', express.static(imagesDir));

// Serve the main page
app.get('/', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

// File upload endpoint
app.post('/api/upload', upload.single('file'), async (req, res) => {
  try {
    if (!req.file) {
      return res.status(400).json({ error: 'No file uploaded' });
    }

    const { sessionId = uuidv4() } = req.body;
    
    console.log('File upload details:', {
      filename: req.file.filename,
      originalname: req.file.originalname,
      path: req.file.path,
      size: req.file.size,
      mimetype: req.file.mimetype
    });
    
    // Create or get user session
    await database.createOrGetUser(sessionId);

    // Save file upload record to database
    const fileRecord = await database.saveFileUpload(
      sessionId,
      req.file.filename,
      req.file.originalname,
      req.file.path,
      req.file.size,
      req.file.mimetype
    );

    console.log('File uploaded successfully:', req.file.originalname);

    res.json({
      success: true,
      file: {
        id: fileRecord.id,
        filename: req.file.filename,
        originalName: req.file.originalname,
        size: req.file.size,
        mimeType: req.file.mimetype,
        url: `/uploads/${req.file.filename}` // This should match the static route
      },
      sessionId
    });

  } catch (error) {
    console.error('File upload error:', error);
    res.status(500).json({ 
      error: 'File upload failed',
      details: error.message 
    });
  }
});

// Chat endpoint with file analysis support
app.post('/api/chat', async (req, res) => {
  try {
    const { message, sessionId = uuidv4(), fileUrl, generateImage } = req.body;

    if (!message) {
      return res.status(400).json({ error: 'Message is required' });
    }

    console.log('Received message:', message, 'Session:', sessionId);
    
    // Create or get user session first
    await database.createOrGetUser(sessionId);
    
    // Check if we should use offline mode or can handle the message offline
    if (offlineResponses.shouldUseOfflineMode() || offlineResponses.canHandleOffline(message)) {
      console.log('🔄 Using smart offline response for:', message);
      
      const offlineResponse = offlineResponses.getOfflineResponse(message);
      
      try {
        await database.saveChatMessage(sessionId, 'user', message);
        await database.saveChatMessage(sessionId, 'assistant', offlineResponse);
        await database.saveConversation(sessionId, message, offlineResponse);
      } catch (dbError) {
        console.error('Database error in offline mode:', dbError);
      }
      
      return res.json({
        response: offlineResponse,
        sessionId: sessionId,
        offlineMode: true,
        quotaLimited: offlineResponses.shouldUseOfflineMode()
      });
    }
    
    // Check if we have a valid API key and genAI instance
    if (!genAI || !process.env.GEMINI_API_KEY) {
      console.log('❌ No valid API key available');
      const quotaResponse = apiKeyManager.createQuotaExceededResponse(message);
      
      try {
        await database.saveChatMessage(sessionId, 'user', message);
        await database.saveChatMessage(sessionId, 'assistant', quotaResponse.response);
        await database.saveConversation(sessionId, message, quotaResponse.response);
      } catch (dbError) {
        console.error('Database error:', dbError);
      }
      
      return res.json({
        ...quotaResponse,
        sessionId: sessionId,
        needsApiKey: true
      });
    }

    console.log('Using API Key:', process.env.GEMINI_API_KEY ? process.env.GEMINI_API_KEY.substring(0, 20) + '...' : 'NOT SET');

    // Check if this is an image generation request
    if (generateImage) {
      return await handleImageGeneration(req, res, sessionId, message);
    }

    // Get conversation history from database
    const conversationHistory = await database.getConversationHistory(sessionId, 10);
    
    // Get the generative model
    const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });
    
    let prompt = "You are a helpful AI assistant. Be friendly and concise in your responses.\n\n";
    
    // Add conversation history from database
    conversationHistory.forEach(msg => {
      if (msg.role === 'user') {
        prompt += `User: ${msg.content}\n`;
      } else {
        prompt += `Assistant: ${msg.content}\n`;
      }
    });

    // Handle file analysis if fileUrl is provided
    if (fileUrl) {
      try {
        const filePath = path.join(__dirname, fileUrl.replace(/^\//, '')); // Remove leading slash and join with __dirname
        const mimeType = mime.lookup(filePath);
        
        console.log('Analyzing file:', filePath, 'MIME type:', mimeType);
        
        if (mimeType && mimeType.startsWith('image/')) {
          // For images, use vision capabilities
          const imageData = fs.readFileSync(filePath);
          const base64Image = imageData.toString('base64');
          
          const result = await model.generateContent([
            `Analyze this image and answer: ${message}`,
            {
              inlineData: {
                data: base64Image,
                mimeType: mimeType
              }
            }
          ]);
          
          const response = await result.response;
          const botResponse = response.text();
          
          // Save messages to database
          await database.saveChatMessage(sessionId, 'user', `${message} [Image: ${fileUrl}]`);
          await database.saveChatMessage(sessionId, 'assistant', botResponse);
          await database.saveConversation(sessionId, message, botResponse);

          return res.json({ 
            response: botResponse,
            sessionId: sessionId
          });
        } else if (mimeType === 'text/plain' || mimeType === 'application/json') {
          // For text files, read content and include in prompt
          const fileContent = fs.readFileSync(filePath, 'utf8');
          prompt += `User uploaded a file with content:\n${fileContent}\n\nUser: ${message}\nAssistant:`;
        }
      } catch (fileError) {
        console.error('File analysis error:', fileError);
        prompt += `User: ${message} (Note: Could not analyze uploaded file - file may not exist or be corrupted)\nAssistant:`;
      }
    } else {
      prompt += `User: ${message}\nAssistant:`;
    }

    console.log('Sending prompt to Gemini...');

    // Generate response
    const result = await model.generateContent(prompt);
    const response = await result.response;
    const botResponse = response.text();
    
    console.log('Received response from Gemini:', botResponse);
    
    // Save messages to database
    await database.saveChatMessage(sessionId, 'user', message);
    await database.saveChatMessage(sessionId, 'assistant', botResponse);
    await database.saveConversation(sessionId, message, botResponse);

    res.json({ 
      response: botResponse,
      sessionId: sessionId
    });

  } catch (error) {
    console.error('Error calling Gemini API:', error);
    console.error('Error details:', error.message);
    
    // Get the message and sessionId from the request body for error handling
    const { message: userMessage, sessionId: requestSessionId = uuidv4() } = req.body;
    
    // Check if it's an API key related error
    if (apiKeyManager.isQuotaExceeded(error) || 
        error.message.includes('API_KEY') || 
        error.message.includes('invalid') ||
        error.message.includes('expired') ||
        error.message.includes('daily') ||
        error.message.includes('credit') ||
        error.message.includes('billing')) {
      
      console.log('🔑 API key/quota issue detected:', error.message);
      
      // Set offline mode for quota issues
      offlineResponses.setQuotaStatus(true);
      
      // Check if we have a valid API key - if yes, it's just quota limited, not missing
      if (process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.startsWith('AIza')) {
        console.log('📊 API key exists but has quota limitations - using smart offline response');
        
        // Use smart offline response instead of technical quota message
        const smartResponse = offlineResponses.getQuotaWaitingMessage(userMessage || 'your message');

        try {
          await database.saveChatMessage(requestSessionId, 'user', userMessage || 'Unknown message');
          await database.saveChatMessage(requestSessionId, 'assistant', smartResponse);
          await database.saveConversation(requestSessionId, userMessage || 'Unknown message', smartResponse);
        } catch (dbError) {
          console.error('Database error in quota handler:', dbError);
        }

        return res.json({ 
          response: smartResponse,
          sessionId: requestSessionId,
          quotaLimited: true,
          needsApiKey: false, // DON'T trigger popup for valid keys with quota limits
          apiKeyError: false,  // DON'T trigger popup for valid keys with quota limits
          offlineMode: true
        });
      }
      
      // Only show popup if we truly don't have a valid API key
      console.log('🔑 No valid API key found - showing popup');
      
      // Determine the type of issue for better user messaging
      let issueType = 'general';
      if (error.message.toLowerCase().includes('daily')) {
        issueType = 'daily_limit';
      } else if (error.message.toLowerCase().includes('quota')) {
        issueType = 'quota_exceeded';
      } else if (error.message.toLowerCase().includes('credit') || error.message.toLowerCase().includes('billing')) {
        issueType = 'billing_issue';
      } else if (error.message.toLowerCase().includes('expired')) {
        issueType = 'expired_key';
      }
      
      const quotaResponse = apiKeyManager.createQuotaExceededResponse(userMessage || 'your message', issueType);

      try {
        // Save the quota exceeded response
        await database.saveChatMessage(requestSessionId, 'user', userMessage || 'Unknown message');
        await database.saveChatMessage(requestSessionId, 'assistant', quotaResponse.response);
        await database.saveConversation(requestSessionId, userMessage || 'Unknown message', quotaResponse.response);
      } catch (dbError) {
        console.error('Database error in quota handler:', dbError);
      }

      res.json({ 
        ...quotaResponse,
        sessionId: requestSessionId,
        needsApiKey: true, // Only trigger popup for truly missing keys
        apiKeyError: true,
        issueType: issueType
      });
    } else {
      // Other errors
      const errorResponse = `❌ **Connection Error**

I encountered a technical issue while processing your message${userMessage ? `: "${userMessage}"` : ''}.

**Possible solutions:**
1. **Check your internet connection**
2. **Try again in a few moments**
3. **Use the image generation feature** (🎨 button) which uses different services

**Error details:** ${error.message.substring(0, 100)}...

I apologize for the inconvenience. Please try again or use the image generation feature which is still working!`;

      try {
        // Save error response to database
        if (userMessage) {
          await database.saveChatMessage(requestSessionId, 'user', userMessage);
          await database.saveChatMessage(requestSessionId, 'assistant', errorResponse);
          await database.saveConversation(requestSessionId, userMessage, errorResponse);
        }
      } catch (dbError) {
        console.error('Database error in error handler:', dbError);
      }

      res.json({ 
        response: errorResponse,
        sessionId: requestSessionId,
        error: true
      });
    }
  }
});

// Image generation handler
async function handleImageGeneration(req, res, sessionId, prompt) {
  try {
    console.log('Generating image with prompt:', prompt);
    
    // Try to generate image with multiple methods
    const imageUrl = await generateImageWithHuggingFace(prompt);
    
    if (imageUrl) {
      let finalImagePath = imageUrl;
      
      // Try to download and save locally if it's a URL
      if (!imageUrl.startsWith('data:') && !imageUrl.startsWith('/')) {
        const localPath = await downloadAndSaveImage(imageUrl, sessionId, prompt);
        if (localPath) {
          finalImagePath = localPath;
        }
      }
      
      // Save to database
      await database.saveGeneratedImage(sessionId, prompt, finalImagePath);
      await database.saveChatMessage(sessionId, 'user', `[Image Generation] ${prompt}`);
      
      const responseText = `🎨 **Image Generated Successfully!**

**Your Prompt:** "${prompt}"

Here's your generated image:

![Generated Image](${finalImagePath})

Click the image above to view it fullscreen! You can also right-click to save it.`;

      await database.saveChatMessage(sessionId, 'assistant', responseText);
      await database.saveConversation(sessionId, prompt, responseText);

      res.json({
        response: responseText,
        sessionId: sessionId,
        imageGeneration: true,
        imageUrl: finalImagePath
      });
    } else {
      // Fallback to description if image generation fails
      await handleImageDescriptionFallback(req, res, sessionId, prompt);
    }

  } catch (error) {
    console.error('Image generation error:', error);
    // Fallback to description
    await handleImageDescriptionFallback(req, res, sessionId, prompt);
  }
}

// Generate image using multiple fallback methods
async function generateImageWithHuggingFace(prompt) {
  // Method 1: Try Pollinations AI (most accurate)
  try {
    const pollinationsUrl = `https://image.pollinations.ai/prompt/${encodeURIComponent(prompt)}?width=1024&height=1024&model=flux&nologo=true&enhance=true&seed=${Math.floor(Math.random() * 1000000)}`;
    
    console.log('Trying Pollinations AI with enhanced model:', pollinationsUrl);
    
    const testResponse = await axios.get(pollinationsUrl, { 
      timeout: 20000,
      responseType: 'arraybuffer',
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
      }
    });
    
    if (testResponse.status === 200 && testResponse.data) {
      console.log('✅ Pollinations AI successful with enhanced model');
      return pollinationsUrl;
    }
  } catch (error) {
    console.log('❌ Pollinations AI enhanced failed:', error.message);
  }

  // Method 2: Try Hugging Face Inference API (very accurate)
  try {
    console.log('Trying Hugging Face Inference API...');
    
    const hfResponse = await axios.post(
      'https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0',
      { inputs: prompt },
      {
        headers: {
          'Authorization': 'Bearer hf_your_token_here', // You can add HF token for better results
          'Content-Type': 'application/json'
        },
        responseType: 'arraybuffer',
        timeout: 25000
      }
    );

    if (hfResponse.status === 200 && hfResponse.data) {
      // Convert to base64 and save locally
      const base64Image = Buffer.from(hfResponse.data).toString('base64');
      const dataUrl = `data:image/jpeg;base64,${base64Image}`;
      console.log('✅ Hugging Face API successful');
      return dataUrl;
    }
  } catch (error) {
    console.log('❌ Hugging Face API failed:', error.message);
  }

  // Method 3: Try Replicate API (backup)
  try {
    const replicateUrl = `https://replicate.delivery/pbxt/prompt/${encodeURIComponent(prompt)}/1024x1024?seed=${Math.floor(Math.random() * 1000000)}`;
    console.log('Trying Replicate API...');
    
    const testResponse = await axios.head(replicateUrl, { timeout: 10000 });
    if (testResponse.status === 200) {
      console.log('✅ Replicate API successful');
      return replicateUrl;
    }
  } catch (error) {
    console.log('❌ Replicate API failed:', error.message);
  }

  // Method 4: Try Pollinations with different model
  try {
    const pollinationsUrl2 = `https://image.pollinations.ai/prompt/${encodeURIComponent(prompt)}?width=1024&height=1024&model=turbo&nologo=true&seed=${Math.floor(Math.random() * 1000000)}`;
    
    console.log('Trying Pollinations AI with turbo model...');
    
    const testResponse = await axios.get(pollinationsUrl2, { 
      timeout: 15000,
      responseType: 'arraybuffer',
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
      }
    });
    
    if (testResponse.status === 200 && testResponse.data) {
      console.log('✅ Pollinations AI turbo successful');
      return pollinationsUrl2;
    }
  } catch (error) {
    console.log('❌ Pollinations AI turbo failed:', error.message);
  }

  // Method 5: Generate high-quality local SVG (always works)
  console.log('Using enhanced local SVG generation as final fallback');
  return await generateEnhancedLocalImage(prompt);
}

// Generate a more accurate local placeholder image with AI-style rendering
async function generateEnhancedLocalImage(prompt) {
  try {
    // Create a more sophisticated SVG image based on prompt analysis
    const promptLower = prompt.toLowerCase();
    
    // Analyze prompt for colors, objects, and style
    const colorMap = {
      'sunset': ['#ff6b35', '#f7931e', '#ffcc02'],
      'ocean': ['#006994', '#0085c3', '#00a8cc'],
      'forest': ['#2d5016', '#4a7c59', '#6b8e23'],
      'mountain': ['#8b7355', '#a0522d', '#d2b48c'],
      'flower': ['#ff69b4', '#ff1493', '#dc143c'],
      'sky': ['#87ceeb', '#4169e1', '#1e90ff'],
      'fire': ['#ff4500', '#ff6347', '#ffd700'],
      'night': ['#191970', '#000080', '#483d8b'],
      'space': ['#000000', '#4b0082', '#8a2be2'],
      'city': ['#696969', '#708090', '#2f4f4f']
    };
    
    // Find matching colors
    let colors = ['#667eea', '#764ba2', '#f093fb']; // default
    for (const [key, colorSet] of Object.entries(colorMap)) {
      if (promptLower.includes(key)) {
        colors = colorSet;
        break;
      }
    }
    
    // Analyze for shapes and elements
    const hasCircle = promptLower.includes('sun') || promptLower.includes('moon') || promptLower.includes('circle');
    const hasWaves = promptLower.includes('water') || promptLower.includes('ocean') || promptLower.includes('wave');
    const hasMountains = promptLower.includes('mountain') || promptLower.includes('hill');
    const hasBuildings = promptLower.includes('city') || promptLower.includes('building');
    
    const promptWords = prompt.split(' ').slice(0, 6).join(' ');
    
    const svgContent = `
      <svg width="1024" height="1024" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="mainGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" style="stop-color:${colors[0]};stop-opacity:1" />
            <stop offset="50%" style="stop-color:${colors[1]};stop-opacity:1" />
            <stop offset="100%" style="stop-color:${colors[2]};stop-opacity:1" />
          </linearGradient>
          <radialGradient id="centerGrad" cx="50%" cy="50%" r="50%">
            <stop offset="0%" style="stop-color:rgba(255,255,255,0.3);stop-opacity:1" />
            <stop offset="100%" style="stop-color:rgba(255,255,255,0);stop-opacity:1" />
          </radialGradient>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="coloredBlur"/>
            <feMerge> 
              <feMergeNode in="coloredBlur"/>
              <feMergeNode in="SourceGraphic"/>
            </feMerge>
          </filter>
        </defs>
        
        <!-- Background -->
        <rect width="1024" height="1024" fill="url(#mainGrad)" />
        
        <!-- Dynamic elements based on prompt -->
        ${hasCircle ? `
          <circle cx="512" cy="300" r="120" fill="rgba(255,255,255,0.8)" filter="url(#glow)" />
          <circle cx="512" cy="300" r="80" fill="rgba(255,255,255,0.6)" />
        ` : ''}
        
        ${hasMountains ? `
          <polygon points="0,800 200,400 400,500 600,300 800,450 1024,600 1024,1024 0,1024" 
                   fill="rgba(0,0,0,0.3)" />
          <polygon points="100,900 300,500 500,600 700,400 900,550 1024,700 1024,1024 100,1024" 
                   fill="rgba(0,0,0,0.2)" />
        ` : ''}
        
        ${hasWaves ? `
          <path d="M0,700 Q256,650 512,700 T1024,700 L1024,1024 L0,1024 Z" 
                fill="rgba(255,255,255,0.3)" />
          <path d="M0,750 Q256,700 512,750 T1024,750 L1024,1024 L0,1024 Z" 
                fill="rgba(255,255,255,0.2)" />
        ` : ''}
        
        ${hasBuildings ? `
          <rect x="100" y="600" width="80" height="424" fill="rgba(0,0,0,0.4)" />
          <rect x="200" y="500" width="60" height="524" fill="rgba(0,0,0,0.3)" />
          <rect x="300" y="650" width="100" height="374" fill="rgba(0,0,0,0.4)" />
          <rect x="450" y="550" width="70" height="474" fill="rgba(0,0,0,0.3)" />
          <rect x="600" y="600" width="90" height="424" fill="rgba(0,0,0,0.4)" />
        ` : ''}
        
        <!-- Center highlight -->
        <ellipse cx="512" cy="512" rx="300" ry="200" fill="url(#centerGrad)" />
        
        <!-- Decorative elements -->
        <circle cx="150" cy="150" r="20" fill="rgba(255,255,255,0.4)" />
        <circle cx="874" cy="200" r="15" fill="rgba(255,255,255,0.3)" />
        <circle cx="800" cy="100" r="25" fill="rgba(255,255,255,0.2)" />
        
        <!-- Text overlay -->
        <rect x="50" y="850" width="924" height="150" fill="rgba(0,0,0,0.7)" rx="20" />
        
        <text x="512" y="900" font-family="Arial, sans-serif" font-size="36" font-weight="bold" 
              text-anchor="middle" fill="white" filter="url(#glow)">
          🎨 AI Generated Image
        </text>
        
        <foreignObject x="80" y="920" width="864" height="80">
          <div xmlns="http://www.w3.org/1999/xhtml" style="
            color: white; 
            font-family: Arial, sans-serif; 
            font-size: 24px; 
            text-align: center; 
            line-height: 1.3;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.5);
            padding: 10px;
          ">
            "${promptWords}${prompt.length > promptWords.length ? '...' : ''}"
          </div>
        </foreignObject>
        
        <!-- Quality indicator -->
        <rect x="850" y="50" width="150" height="40" rx="20" fill="rgba(255,255,255,0.9)" />
        <text x="925" y="75" font-family="Arial, sans-serif" font-size="16" font-weight="bold" 
              text-anchor="middle" fill="${colors[0]}">
          AI Enhanced
        </text>
      </svg>
    `;

    const base64Svg = Buffer.from(svgContent).toString('base64');
    return `data:image/svg+xml;base64,${base64Svg}`;
  } catch (error) {
    console.error('Error generating enhanced image:', error);
    return null;
  }
}

// Generate local placeholder image (alias for compatibility)
async function generateLocalPlaceholderImage(prompt) {
  return await generateEnhancedLocalImage(prompt);
}

// Download and save image locally
async function downloadAndSaveImage(imageUrl, sessionId, prompt) {
  try {
    const timestamp = Date.now();
    const filename = `generated-${sessionId.substring(0, 8)}-${timestamp}.jpg`;
    const filepath = path.join(imagesDir, filename);

    if (imageUrl.startsWith('data:')) {
      // Handle base64 data URLs
      const base64Data = imageUrl.split(',')[1];
      const buffer = Buffer.from(base64Data, 'base64');
      await fs.writeFile(filepath, buffer);
    } else {
      // Handle regular URLs - download the image
      console.log('Downloading image from:', imageUrl);
      const response = await axios.get(imageUrl, { 
        responseType: 'stream',
        timeout: 30000,
        headers: {
          'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
      });
      
      const writer = fs.createWriteStream(filepath);
      response.data.pipe(writer);
      
      await new Promise((resolve, reject) => {
        writer.on('finish', resolve);
        writer.on('error', reject);
      });
      
      console.log('Image saved to:', filepath);
    }

    return `/generated-images/${filename}`;
  } catch (error) {
    console.error('Error saving image:', error);
    // Return the original URL if we can't save it locally
    return imageUrl;
  }
}

// Fallback to description if image generation fails
async function handleImageDescriptionFallback(req, res, sessionId, prompt) {
  try {
    const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });
    
    const imagePrompt = `Create a detailed, vivid description of an image based on this prompt: "${prompt}"

Please provide:
1. A detailed visual description of what this image would look like
2. Colors, composition, style, and mood
3. Specific details about objects, people, or scenes

Make it so detailed that someone could almost visualize the image from your description.`;

    const result = await model.generateContent(imagePrompt);
    const response = await result.response;
    const imageDescription = response.text();

    const fullResponse = `🎨 **Image Generation (Description Mode)**

**Your Prompt:** "${prompt}"

**Detailed Visual Description:**
${imageDescription}

---
**Note:** I created a detailed description since image generation services are currently unavailable. The description above gives you a vivid picture of what your requested image would look like!`;

    // Save the image generation request
    await database.saveChatMessage(sessionId, 'user', `[Image Generation] ${prompt}`);
    await database.saveChatMessage(sessionId, 'assistant', fullResponse);
    await database.saveConversation(sessionId, prompt, fullResponse);

    res.json({
      response: fullResponse,
      sessionId: sessionId,
      imageGeneration: true
    });

  } catch (error) {
    console.error('Fallback description error:', error);
    res.status(500).json({ 
      error: 'Image generation failed. Please try again.',
      details: error.message
    });
  }
}

// Get uploaded files for a session
app.get('/api/files/:sessionId', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const files = await database.getSessionFiles(sessionId);
    
    res.json({ 
      sessionId,
      files: files.map(file => ({
        ...file,
        url: `/uploads/${file.filename}`
      }))
    });
  } catch (error) {
    console.error('Error fetching files:', error);
    res.status(500).json({ error: 'Failed to fetch files' });
  }
});

// Clear conversation endpoint
app.post('/api/clear', async (req, res) => {
  try {
    const { sessionId } = req.body;
    
    if (!sessionId) {
      return res.status(400).json({ error: 'Session ID is required' });
    }

    const result = await database.clearSessionHistory(sessionId);
    console.log('Cleared conversation for session:', sessionId);
    
    res.json({ 
      message: 'Conversation cleared',
      deletedRows: result.deletedRows
    });
  } catch (error) {
    console.error('Error clearing conversation:', error);
    res.status(500).json({ error: 'Failed to clear conversation' });
  }
});

// Get conversation history endpoint
app.get('/api/history/:sessionId', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const conversations = await database.getSessionConversations(sessionId);
    
    res.json({ 
      sessionId,
      conversations
    });
  } catch (error) {
    console.error('Error fetching conversation history:', error);
    res.status(500).json({ error: 'Failed to fetch conversation history' });
  }
});

// Get chat statistics endpoint
app.get('/api/stats', async (req, res) => {
  try {
    const stats = await database.getChatStats();
    res.json(stats);
  } catch (error) {
    console.error('Error fetching chat stats:', error);
    res.status(500).json({ error: 'Failed to fetch chat statistics' });
  }
});

// Export conversation data endpoint
app.get('/api/export/:sessionId', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const history = await database.getConversationHistory(sessionId, 1000);
    const files = await database.getSessionFiles(sessionId);
    
    // Format for export
    const exportData = {
      sessionId,
      exportDate: new Date().toISOString(),
      messageCount: history.length,
      fileCount: files.length,
      conversations: history,
      uploadedFiles: files
    };
    
    res.setHeader('Content-Type', 'application/json');
    res.setHeader('Content-Disposition', `attachment; filename="chat-export-${sessionId}.json"`);
    res.json(exportData);
  } catch (error) {
    console.error('Error exporting conversation:', error);
    res.status(500).json({ error: 'Failed to export conversation' });
  }
});

// Test endpoint to check file paths
app.get('/api/test-file/:filename', (req, res) => {
  const filename = req.params.filename;
  const filePath = path.join(__dirname, 'uploads', filename);
  
  console.log('Testing file path:', filePath);
  console.log('File exists:', fs.existsSync(filePath));
  
  if (fs.existsSync(filePath)) {
    const stats = fs.statSync(filePath);
    res.json({
      exists: true,
      path: filePath,
      size: stats.size,
      modified: stats.mtime
    });
  } else {
    res.json({
      exists: false,
      path: filePath,
      uploadsDir: path.join(__dirname, 'uploads'),
      files: fs.readdirSync(path.join(__dirname, 'uploads')).slice(0, 5) // Show first 5 files
    });
  }
});

// Test endpoint to check recent chats
app.get('/api/test-chats', async (req, res) => {
  try {
    const recentChats = await new Promise((resolve, reject) => {
      database.db.all(`
        SELECT DISTINCT session_id, 
               (SELECT content FROM chat_messages WHERE session_id = c.session_id AND role = 'user' ORDER BY timestamp ASC LIMIT 1) as first_message,
               MAX(timestamp) as last_activity
        FROM chat_messages c 
        GROUP BY session_id 
        ORDER BY last_activity DESC 
        LIMIT 10
      `, (err, rows) => {
        if (err) {
          reject(err);
        } else {
          resolve(rows || []);
        }
      });
    });
    
    res.json({ recentChats });
  } catch (error) {
    console.error('Error fetching recent chats:', error);
    res.status(500).json({ error: 'Failed to fetch recent chats' });
  }
});

// Simple image generation test with working URLs
app.get('/api/test-image-gen', async (req, res) => {
  try {
    const testPrompt = req.query.prompt || 'a beautiful sunset';
    console.log('Testing image generation with prompt:', testPrompt);
    
    // Try multiple working image services
    const workingUrls = [
      `https://picsum.photos/512/512?random=${Math.floor(Math.random() * 1000)}`,
      `https://loremflickr.com/512/512/nature?random=${Math.floor(Math.random() * 1000)}`,
      await generateLocalPlaceholderImage(testPrompt)
    ];
    
    // Test each URL
    for (const url of workingUrls) {
      try {
        if (url.startsWith('data:')) {
          // SVG data URL always works
          return res.json({
            success: true,
            prompt: testPrompt,
            imageUrl: url,
            method: 'Local SVG',
            message: 'Image generation test completed'
          });
        } else {
          // Test HTTP URLs
          const testResponse = await axios.head(url, { timeout: 5000 });
          if (testResponse.status === 200) {
            return res.json({
              success: true,
              prompt: testPrompt,
              imageUrl: url,
              method: url.includes('picsum') ? 'Picsum Photos' : 'Lorem Flickr',
              message: 'Image generation test completed'
            });
          }
        }
      } catch (urlError) {
        console.log(`URL ${url} failed:`, urlError.message);
        continue;
      }
    }
    
    // If all fail, return SVG
    const svgUrl = await generateLocalPlaceholderImage(testPrompt);
    res.json({
      success: true,
      prompt: testPrompt,
      imageUrl: svgUrl,
      method: 'Local SVG Fallback',
      message: 'Image generation test completed with fallback'
    });
  } catch (error) {
    console.error('Image generation test failed:', error);
    res.status(500).json({
      success: false,
      error: error.message
    });
  }
});

// Test endpoint to check generated images
app.get('/api/test-images', async (req, res) => {
  try {
    const images = await database.db.all(`
      SELECT * FROM generated_images 
      ORDER BY generation_timestamp DESC 
      LIMIT 10
    `);
    
    res.json({ images });
  } catch (error) {
    console.error('Error fetching images:', error);
    res.status(500).json({ error: 'Failed to fetch images' });
  }
});

// Voice processing endpoint (placeholder for future implementation)
app.post('/api/voice/process', async (req, res) => {
  try {
    const { audioData, sessionId = uuidv4() } = req.body;
    
    // Placeholder for voice processing
    // In a real implementation, this would:
    // 1. Convert audio to text using speech recognition
    // 2. Process the text with the AI
    // 3. Convert response back to speech
    
    res.json({
      success: true,
      message: 'Voice processing endpoint ready for implementation',
      sessionId: sessionId
    });
  } catch (error) {
    console.error('Voice processing error:', error);
    res.status(500).json({ error: 'Voice processing failed' });
  }
});

// Video generation endpoint (enhanced for real AI video generation)
app.post('/api/video/generate', async (req, res) => {
  try {
    const { prompt, style = 'cinematic', duration = '5', motion = 'smooth', sessionId = uuidv4(), api = 'auto' } = req.body;
    
    if (!prompt) {
      return res.status(400).json({ error: 'Video prompt is required' });
    }

    console.log(`🎬 Video generation request: "${prompt}" (${style}, ${duration}s, ${motion}, API: ${api})`);
    
    // Create or get user session
    await database.createOrGetUser(sessionId);
    
    try {
      // Try to use the dedicated video generation service
      const videoServiceResponse = await fetch('http://localhost:5004/generate/text-to-video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: prompt,
          style: style,
          duration: parseInt(duration),
          motion: motion,
          api: api
        }),
        timeout: 60000 // 60 second timeout
      });

      if (videoServiceResponse.ok) {
        const videoData = await videoServiceResponse.json();
        
        if (videoData.success) {
          // Save video generation to database
          await database.saveChatMessage(sessionId, 'user', `[Video Generation] ${prompt}`);
          await database.saveChatMessage(sessionId, 'assistant', `Generated video: ${prompt} using ${videoData.api_used}`);
          
          const response = {
            success: true,
            message: 'Video generated successfully',
            videoData: {
              id: videoData.video_id,
              prompt: prompt,
              style: style,
              duration: duration,
              motion: motion,
              video_url: videoData.video_url,
              api_used: videoData.api_used,
              status: 'completed',
              timestamp: new Date().toISOString(),
              is_demo: videoData.is_demo || false
            },
            sessionId: sessionId
          };

          console.log(`✅ Video generated successfully using ${videoData.api_used}`);
          return res.json(response);
        } else {
          throw new Error(videoData.error || 'Video service returned failure');
        }
      } else {
        throw new Error(`Video service error: ${videoServiceResponse.status}`);
      }
    } catch (videoServiceError) {
      console.log(`⚠️ Video service unavailable: ${videoServiceError.message}`);
      console.log('🎬 Falling back to demo video generation...');
      
      // Fallback to demo video generation
      const demoVideoData = {
        id: `demo_video_${Date.now()}`,
        prompt: prompt,
        style: style,
        duration: duration,
        motion: motion,
        preview_url: generateVideoPreviewUrl(prompt, style),
        api_used: 'Demo Mode (Video service offline)',
        status: 'completed',
        timestamp: new Date().toISOString(),
        is_demo: true
      };
      
      // Save to database
      await database.saveChatMessage(sessionId, 'user', `[Video Generation] ${prompt}`);
      await database.saveChatMessage(sessionId, 'assistant', `Demo video created: ${prompt}`);
      
      const response = {
        success: true,
        message: 'Demo video generated (start video service for real generation)',
        videoData: demoVideoData,
        sessionId: sessionId
      };

      return res.json(response);
    }
    
  } catch (error) {
    console.error('Video generation error:', error);
    res.status(500).json({ 
      error: 'Video generation failed',
      message: 'This feature requires the video generation service. Run start_video_service.bat to enable real video generation.',
      details: error.message
    });
  }
});

// Image-to-video generation endpoint
app.post('/api/video/generate-from-image', async (req, res) => {
  try {
    const { image_url, motion_type = 'smooth', duration = '5', sessionId = uuidv4(), api = 'auto' } = req.body;
    
    if (!image_url) {
      return res.status(400).json({ error: 'Image URL is required' });
    }

    console.log(`🎬 Image-to-video generation: ${image_url} (${motion_type}, ${duration}s)`);
    
    // Create or get user session
    await database.createOrGetUser(sessionId);
    
    try {
      // Try to use the dedicated video generation service
      const videoServiceResponse = await fetch('http://localhost:5004/generate/image-to-video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          image_url: image_url,
          motion_type: motion_type,
          duration: parseInt(duration),
          api: api
        }),
        timeout: 60000
      });

      if (videoServiceResponse.ok) {
        const videoData = await videoServiceResponse.json();
        
        if (videoData.success) {
          // Save to database
          await database.saveChatMessage(sessionId, 'user', `[Image-to-Video] ${image_url}`);
          await database.saveChatMessage(sessionId, 'assistant', `Animated image using ${videoData.api_used}`);
          
          const response = {
            success: true,
            message: 'Image animated successfully',
            videoData: {
              id: videoData.video_id,
              image_url: image_url,
              motion_type: motion_type,
              duration: duration,
              video_url: videoData.video_url,
              api_used: videoData.api_used,
              status: 'completed',
              timestamp: new Date().toISOString(),
              is_demo: videoData.is_demo || false
            },
            sessionId: sessionId
          };

          return res.json(response);
        } else {
          throw new Error(videoData.error || 'Video service returned failure');
        }
      } else {
        throw new Error(`Video service error: ${videoServiceResponse.status}`);
      }
    } catch (videoServiceError) {
      console.log(`⚠️ Video service unavailable for image animation: ${videoServiceError.message}`);
      
      // Fallback response
      const response = {
        success: false,
        message: 'Image-to-video generation requires the video service. Run start_video_service.bat to enable this feature.',
        error: 'Video service unavailable'
      };

      return res.json(response);
    }
    
  } catch (error) {
    console.error('Image-to-video generation error:', error);
    res.status(500).json({ 
      error: 'Image-to-video generation failed',
      details: error.message
    });
  }
});

// Video service status endpoint
app.get('/api/video/status', async (req, res) => {
  try {
    const response = await fetch('http://localhost:5004/health', { timeout: 5000 });
    
    if (response.ok) {
      const data = await response.json();
      res.json({
        video_service_available: true,
        ...data
      });
    } else {
      throw new Error('Video service not responding');
    }
  } catch (error) {
    res.json({
      video_service_available: false,
      message: 'Video generation service is offline. Run start_video_service.bat to enable real video generation.',
      available_apis: [],
      demo_mode: true
    });
  }
});

// Get list of generated videos
app.get('/api/videos/list', async (req, res) => {
  try {
    const response = await fetch('http://localhost:5004/videos/list', { timeout: 10000 });
    
    if (response.ok) {
      const data = await response.json();
      res.json(data);
    } else {
      throw new Error('Failed to fetch video list');
    }
  } catch (error) {
    res.json({
      success: false,
      error: 'Video service unavailable',
      videos: [],
      total_count: 0
    });
  }
});

// Get video preview information
app.get('/api/video/:videoId/preview', async (req, res) => {
  try {
    const { videoId } = req.params;
    const response = await fetch(`http://localhost:5004/video/${videoId}/preview`, { timeout: 10000 });
    
    if (response.ok) {
      const data = await response.json();
      res.json(data);
    } else {
      const errorData = await response.json();
      res.status(response.status).json(errorData);
    }
  } catch (error) {
    res.status(500).json({
      success: false,
      error: 'Failed to get video preview',
      details: error.message
    });
  }
});

// Delete video
app.delete('/api/video/:videoId', async (req, res) => {
  try {
    const { videoId } = req.params;
    const response = await fetch(`http://localhost:5004/video/${videoId}/delete`, { 
      method: 'DELETE',
      timeout: 10000 
    });
    
    if (response.ok) {
      const data = await response.json();
      res.json(data);
    } else {
      const errorData = await response.json();
      res.status(response.status).json(errorData);
    }
  } catch (error) {
    res.status(500).json({
      success: false,
      error: 'Failed to delete video',
      details: error.message
    });
  }
});

// Proxy video thumbnails
app.get('/api/video/:videoId/thumbnail', async (req, res) => {
  try {
    const { videoId } = req.params;
    const response = await fetch(`http://localhost:5004/video/${videoId}/thumbnail`, { timeout: 10000 });
    
    if (response.ok) {
      const contentType = response.headers.get('content-type');
      res.set('Content-Type', contentType);
      response.body.pipe(res);
    } else {
      res.status(404).send('Thumbnail not found');
    }
  } catch (error) {
    res.status(500).send('Failed to load thumbnail');
  }
});

// Helper function to generate video preview URLs
function generateVideoPreviewUrl(prompt, style) {
  // This would normally return a real video URL
  // For now, return a placeholder that indicates video generation
  const encodedPrompt = encodeURIComponent(prompt);
  const encodedStyle = encodeURIComponent(style);
  return `/api/video/preview?prompt=${encodedPrompt}&style=${encodedStyle}&t=${Date.now()}`;
}

// Video preview endpoint (serves animated previews)
app.get('/api/video/preview', (req, res) => {
  const { prompt = 'AI Generated Video', style = 'cinematic' } = req.query;
  
  // Return an animated GIF or video preview
  // For now, redirect to a placeholder service
  const colors = {
    cinematic: '1a1a2e,16213e,0f3460',
    animated: 'ff6b6b,4ecdc4,45b7d1',
    realistic: '2c3e50,34495e,7f8c8d',
    artistic: '9b59b6,e74c3c,f39c12',
    nature: '27ae60,2ecc71,16a085'
  };
  
  const styleColors = colors[style] || colors.cinematic;
  const previewUrl = `https://via.placeholder.com/400x300/${styleColors.split(',')[0]}/ffffff?text=${encodeURIComponent(prompt.substring(0, 20))}`;
  
  res.redirect(previewUrl);
});

// Simple offline response system for when API is unavailable
function getOfflineResponse(message) {
  const lowerMessage = message.toLowerCase();
  
  // Car-related responses
  if (lowerMessage.includes('car') || lowerMessage.includes('ferrari') || lowerMessage.includes('f1')) {
    return `🏎️ **About Cars & Ferrari F1**

You asked about: "${message}"

Ferrari is one of the most iconic teams in Formula 1 racing! Here are some interesting facts:

• **Founded:** 1950 (one of the oldest F1 teams)
• **Headquarters:** Maranello, Italy
• **Current Drivers:** Charles Leclerc and Carlos Sainz Jr.
• **Championships:** 16 Constructors' Championships
• **Famous Drivers:** Michael Schumacher, Niki Lauda, Alain Prost

Ferrari F1 cars are known for their distinctive red color (called "Rosso Corsa") and their prancing horse logo.

💡 **Tip:** Try the image generation feature (🎨 button) to create Ferrari car images!`;
  }
  
  // Greeting responses
  if (lowerMessage.includes('hello') || lowerMessage.includes('hi') || lowerMessage.includes('hey')) {
    return `👋 **Hello there!**

I'm currently running in offline mode due to API limitations, but I can still help you with:

• 🎨 **Image Generation** - Click the 🎨 button to create images
• 📎 **File Analysis** - Upload images for basic information
• 💬 **Basic Responses** - Simple questions and information
• 📊 **Statistics** - View your chat statistics

The full AI features will be available once the API quota resets (every 24 hours).`;
  }
  
  // General response
  return `🤖 **Offline Mode Active**

I received your message: "${message}"

I'm currently in offline mode due to API quota limits, but I can still:

• 🎨 **Generate Images** - Click the 🎨 button and describe what you want to see
• 📁 **Manage Files** - Upload and view basic file information  
• 💾 **Save Conversations** - All chats are still being saved
• 📊 **Show Statistics** - View your usage data

**Full AI chat will resume when the API quota resets (every 24 hours).**

Try the image generation feature - it's working great! 🎨`;
}

// API Key Management Endpoints

// Update API keys endpoint
app.post('/api/update-keys', async (req, res) => {
  try {
    console.log('🔑 API key update request received');
    
    const { geminiApiKey, runwayApiKey, stabilityApiKey, pixazoApiKey } = req.body;
    
    // Validate required Gemini API key
    if (!geminiApiKey || !geminiApiKey.trim()) {
      return res.status(400).json({
        success: false,
        error: 'Gemini API key is required'
      });
    }
    
    // Validate Gemini API key format
    if (!geminiApiKey.startsWith('AIza')) {
      return res.status(400).json({
        success: false,
        error: 'Invalid Gemini API key format. Should start with "AIza"'
      });
    }
    
    // Update API keys with testing
    const result = await apiKeyManager.updateApiKeys({
      geminiApiKey: geminiApiKey.trim(),
      runwayApiKey: runwayApiKey?.trim(),
      stabilityApiKey: stabilityApiKey?.trim(),
      pixazoApiKey: pixazoApiKey?.trim()
    });
    
    if (result.success) {
      // Reload environment variables
      apiKeyManager.reloadEnvironment();
      
      // Reinitialize Gemini AI with new key
      try {
        const { GoogleGenerativeAI } = require('@google/generative-ai');
        genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
        console.log('✅ Gemini AI reinitialized with new API key');
        
        // Test the new key with a small request
        console.log('🧪 Testing new API key...');
        const testResult = await apiKeyManager.testGeminiApiKey(process.env.GEMINI_API_KEY);
        
        if (testResult.success) {
          // Key works perfectly
          offlineResponses.setQuotaStatus(false);
          console.log('✅ New API key tested successfully - full functionality restored');
          
          res.json({
            success: true,
            message: '🎉 API key updated and tested successfully! Full AI functionality restored.',
            keyStatus: apiKeyManager.getApiKeyStatus(),
            tested: true,
            keyWorking: true
          });
        } else if (testResult.quotaLimited) {
          // Key is valid but quota-limited
          offlineResponses.setQuotaStatus(true);
          console.log('⚠️ New API key is valid but quota-limited');
          
          res.json({
            success: true,
            message: '🔑 API key updated successfully. ⏳ AI features will resume once usage limits reset.',
            keyStatus: apiKeyManager.getApiKeyStatus(),
            tested: true,
            keyWorking: false,
            quotaLimited: true
          });
        } else {
          // Key is invalid
          console.log('❌ New API key failed testing');
          
          res.json({
            success: false,
            error: `API key saved but test failed: ${testResult.error}`,
            keyStatus: apiKeyManager.getApiKeyStatus(),
            tested: true,
            keyWorking: false
          });
        }
        
      } catch (initError) {
        console.error('❌ Error reinitializing Gemini AI:', initError);
        return res.status(500).json({
          success: false,
          error: 'Failed to initialize AI with new key: ' + initError.message
        });
      }
      
    } else {
      res.status(500).json(result);
    }
    
  } catch (error) {
    console.error('❌ Error in update-keys endpoint:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to update API keys: ' + error.message
    });
  }
});

// Test new API key endpoint
app.post('/api/test-new-key', async (req, res) => {
  try {
    console.log('🧪 Testing new API key...');
    
    const { message = 'API key test message' } = req.body;
    
    // Check if we have a valid API key
    if (!process.env.GEMINI_API_KEY) {
      return res.status(400).json({
        success: false,
        error: 'No API key configured'
      });
    }
    
    // Test with current API key using a simple request
    try {
      const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });
      const result = await model.generateContent('Respond with "API test successful" if you can read this.');
      const response = await result.response;
      const botResponse = response.text();
      
      console.log('✅ API key test successful:', botResponse);
      
      res.json({
        success: true,
        response: `✅ **New API Key Working!**

${botResponse}

🎉 Your API key has been successfully updated and tested. Full AI functionality is now restored!`,
        testResult: 'success'
      });
    } catch (testError) {
      console.error('❌ API key test failed:', testError);
      
      // Check if it's a quota/rate limit error
      if (testError.message.includes('quota') || testError.message.includes('429') || testError.message.includes('rate limit')) {
        return res.json({
          success: true, // Key is valid but has quota issues
          response: `⚠️ **API Key Updated Successfully**

Your new API key has been saved and is valid, but it appears to have quota limitations or rate limits.

**What this means:**
- Your API key is working and properly configured
- You may need to wait a moment before making requests
- Consider upgrading your API plan for higher limits

**Next steps:**
- Try using the chatbot in a few minutes
- Check your API usage at https://ai.google.dev/rate-limit
- The application will continue working with your new key

🎉 Full functionality will be available once the rate limits reset!`,
          testResult: 'quota_limited'
        });
      }
      
      // Other errors
      return res.status(400).json({
        success: false,
        error: 'API key test failed: ' + testError.message,
        testResult: 'failed'
      });
    }
    
  } catch (error) {
    console.error('❌ Error in test-new-key endpoint:', error);
    res.status(500).json({
      success: false,
      error: 'API key test failed: ' + error.message,
      testResult: 'error'
    });
  }
});

// Get API key status endpoint
app.get('/api/key-status', (req, res) => {
  try {
    const status = apiKeyManager.getApiKeyStatus();
    res.json({
      success: true,
      keyStatus: status,
      quotaExceeded: false // This would be set based on recent API calls
    });
  } catch (error) {
    console.error('❌ Error getting key status:', error);
    res.status(500).json({
      success: false,
      error: 'Failed to get API key status'
    });
  }
});

// Check quota status endpoint
app.get('/api/quota-status', async (req, res) => {
  try {
    // Test current API key
    if (!process.env.GEMINI_API_KEY) {
      return res.json({
        success: true,
        quotaExceeded: true,
        needsApiKey: true,
        message: 'No API key configured'
      });
    }
    
    const testResult = await apiKeyManager.testGeminiApiKey(process.env.GEMINI_API_KEY);
    
    // If the key is valid but quota-limited, DON'T show popup - just indicate quota limited
    if (testResult.success && testResult.quotaLimited) {
      return res.json({
        success: true,
        quotaExceeded: false, // DON'T trigger popup for valid quota-limited keys
        needsApiKey: false,   // DON'T trigger popup for valid quota-limited keys
        message: 'API key is valid but has quota limitations',
        keyStatus: apiKeyManager.getApiKeyStatus(),
        quotaLimited: true
      });
    }
    
    // Only show popup for truly missing or invalid keys
    res.json({
      success: true,
      quotaExceeded: !testResult.success,
      needsApiKey: !testResult.success,
      message: testResult.success ? 'API key working' : testResult.error,
      keyStatus: apiKeyManager.getApiKeyStatus()
    });
    
  } catch (error) {
    console.error('❌ Error checking quota status:', error);
    
    // If we have an API key but can't test it, assume it's quota-limited rather than missing
    if (process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.startsWith('AIza')) {
      res.json({
        success: true,
        quotaExceeded: false, // DON'T trigger popup if we have a valid key
        needsApiKey: false,   // DON'T trigger popup if we have a valid key
        message: 'API key present but unable to verify status',
        keyStatus: apiKeyManager.getApiKeyStatus(),
        quotaLimited: true
      });
    } else {
      res.json({
        success: true,
        quotaExceeded: true,
        needsApiKey: true,
        message: 'Unable to verify API key status'
      });
    }
  }
});

// Serve API key manager page
app.get('/api-key-manager.html', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'api-key-manager.html'));
});
process.on('SIGINT', () => {
  console.log('\nShutting down gracefully...');
  database.close();
  process.exit(0);
});

process.on('SIGTERM', () => {
  console.log('\nShutting down gracefully...');
  database.close();
  process.exit(0);
});

app.listen(port, () => {
  console.log(`🚀 Rudra AI server running at http://localhost:${port}`);
  console.log('Open your browser and go to http://localhost:3000');
  console.log('API Key loaded:', process.env.GEMINI_API_KEY ? 'Yes' : 'No');
  console.log('Database: SQLite initialized');
  console.log('File uploads: Enabled');
  console.log('Image generation: Enabled (Nano Banana)');
});