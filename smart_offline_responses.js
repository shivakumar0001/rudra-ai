// Smart Offline Response System
// Handles common queries without hitting the API to save quota

class SmartOfflineResponses {
    constructor() {
        this.quotaExceeded = false;
        this.lastQuotaCheck = 0;
        this.quotaCheckInterval = 5 * 60 * 1000; // 5 minutes
        
        // Hardcoded responses for common queries
        this.definitions = {
            'aiml': 'AIML (Artificial Intelligence Markup Language) is an XML-based language used to create rule-based chatbots by defining patterns and corresponding responses.',
            'ai': 'Artificial Intelligence (AI) refers to computer systems that can perform tasks typically requiring human intelligence, such as learning, reasoning, and problem-solving.',
            'ml': 'Machine Learning (ML) is a subset of AI that enables computers to learn and improve from experience without being explicitly programmed.',
            'chatbot': 'A chatbot is an AI-powered software application designed to simulate human conversation through text or voice interactions.',
            'api': 'API (Application Programming Interface) is a set of protocols and tools that allows different software applications to communicate with each other.',
            'json': 'JSON (JavaScript Object Notation) is a lightweight, text-based data interchange format that is easy for humans to read and write.',
            'html': 'HTML (HyperText Markup Language) is the standard markup language used to create web pages and web applications.',
            'css': 'CSS (Cascading Style Sheets) is a stylesheet language used to describe the presentation and styling of HTML documents.',
            'javascript': 'JavaScript is a high-level, interpreted programming language primarily used for creating interactive web pages and web applications.',
            'python': 'Python is a high-level, interpreted programming language known for its simplicity, readability, and versatility in various applications.',
            'nodejs': 'Node.js is a JavaScript runtime environment that allows developers to run JavaScript code on the server-side.',
            'react': 'React is a popular JavaScript library for building user interfaces, particularly for web applications with dynamic content.',
            'database': 'A database is an organized collection of structured information or data, typically stored electronically in a computer system.',
            'sql': 'SQL (Structured Query Language) is a programming language designed for managing and manipulating relational databases.'
        };
        
        this.greetings = [
            'Hello! How can I help you today?',
            'Hi there! What would you like to know?',
            'Greetings! I\'m here to assist you.',
            'Hello! Feel free to ask me anything.',
            'Hi! What can I do for you today?'
        ];
        
        this.smallTalk = {
            'how are you': 'I\'m doing great, thank you for asking! How can I help you today?',
            'what is your name': 'I\'m Rudra AI, your advanced AI assistant powered by Gemini. Nice to meet you!',
            'who are you': 'I\'m Rudra AI, an advanced AI assistant designed to help answer questions and assist with various tasks.',
            'what can you do': 'I can help with definitions, answer questions, generate images, analyze files, and much more! What would you like to try?',
            'thank you': 'You\'re very welcome! Is there anything else I can help you with?',
            'thanks': 'My pleasure! Feel free to ask if you need anything else.',
            'bye': 'Goodbye! Have a great day!',
            'goodbye': 'See you later! Come back anytime you need help.',
            'help': 'I can help with:\n• Answering questions and definitions\n• Generating images\n• Analyzing uploaded files\n• General conversation\n• And much more! What would you like to try?'
        };
    }

    // Check if we should use offline mode
    shouldUseOfflineMode() {
        return this.quotaExceeded;
    }

    // Set quota status
    setQuotaStatus(exceeded) {
        this.quotaExceeded = exceeded;
        this.lastQuotaCheck = Date.now();
        console.log(`📊 Quota status updated: ${exceeded ? 'EXCEEDED' : 'AVAILABLE'}`);
    }

    // Test if we can make API calls again
    async testApiAvailability(testFunction) {
        const now = Date.now();
        if (now - this.lastQuotaCheck < this.quotaCheckInterval) {
            return false; // Too soon to test again
        }

        try {
            await testFunction('test');
            this.setQuotaStatus(false);
            return true;
        } catch (error) {
            if (error.message.includes('429') || error.message.includes('quota')) {
                this.setQuotaStatus(true);
            }
            return false;
        }
    }

    // Get offline response for a message
    getOfflineResponse(message) {
        const lowerMessage = message.toLowerCase().trim();
        
        // Handle greetings
        if (this.isGreeting(lowerMessage)) {
            return this.getRandomGreeting();
        }
        
        // Handle small talk
        if (this.smallTalk[lowerMessage]) {
            return this.smallTalk[lowerMessage];
        }
        
        // Handle definitions
        const definition = this.getDefinition(lowerMessage);
        if (definition) {
            return definition;
        }
        
        // Handle "what is" questions
        const whatIsMatch = lowerMessage.match(/what is (.+?)(\?|$)/);
        if (whatIsMatch) {
            const term = whatIsMatch[1].trim();
            const definition = this.getDefinition(term);
            if (definition) {
                return definition;
            }
        }
        
        // Handle "define" questions
        const defineMatch = lowerMessage.match(/define (.+?)(\?|$)/);
        if (defineMatch) {
            const term = defineMatch[1].trim();
            const definition = this.getDefinition(term);
            if (definition) {
                return definition;
            }
        }
        
        // Default offline response
        return this.getQuotaWaitingMessage(message);
    }

    // Check if message is a greeting
    isGreeting(message) {
        const greetingPatterns = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening'];
        return greetingPatterns.some(pattern => message.includes(pattern));
    }

    // Get random greeting
    getRandomGreeting() {
        return this.greetings[Math.floor(Math.random() * this.greetings.length)];
    }

    // Get definition for a term
    getDefinition(term) {
        const cleanTerm = term.toLowerCase().replace(/[^\w\s]/g, '').trim();
        
        // Direct match
        if (this.definitions[cleanTerm]) {
            return `📚 **${cleanTerm.toUpperCase()}**: ${this.definitions[cleanTerm]}`;
        }
        
        // Partial match
        for (const [key, value] of Object.entries(this.definitions)) {
            if (cleanTerm.includes(key) || key.includes(cleanTerm)) {
                return `📚 **${key.toUpperCase()}**: ${value}`;
            }
        }
        
        return null;
    }

    // Get quota waiting message
    getQuotaWaitingMessage(originalMessage) {
        return `⚡ **I'm taking a quick break!**

I received your message: "${originalMessage}"

I'm currently resting to manage my energy efficiently. Here's what you can do:

**🎯 Available Right Now:**
• 🎨 **Generate Images** - Create amazing visuals
• 📁 **Upload Files** - I can analyze documents and images
• 💾 **View Chat History** - Browse our previous conversations
• 📚 **Ask for Definitions** - I know lots of tech terms!

**💡 Try asking:**
• "Define AI" or "What is machine learning?"
• Upload an image for analysis
• Generate an image with a creative prompt

**⏰ Full AI features will resume automatically in a few minutes.**

*This helps me provide better service for everyone!*`;
    }

    // Check if message can be handled offline
    canHandleOffline(message) {
        const lowerMessage = message.toLowerCase().trim();
        
        // Can handle greetings
        if (this.isGreeting(lowerMessage)) return true;
        
        // Can handle small talk
        if (this.smallTalk[lowerMessage]) return true;
        
        // Can handle definitions
        if (this.getDefinition(lowerMessage)) return true;
        
        // Can handle "what is" questions
        if (lowerMessage.match(/what is (.+?)(\?|$)/)) {
            const term = lowerMessage.match(/what is (.+?)(\?|$)/)[1].trim();
            return !!this.getDefinition(term);
        }
        
        // Can handle "define" questions
        if (lowerMessage.match(/define (.+?)(\?|$)/)) {
            const term = lowerMessage.match(/define (.+?)(\?|$)/)[1].trim();
            return !!this.getDefinition(term);
        }
        
        return false;
    }
}

module.exports = SmartOfflineResponses;