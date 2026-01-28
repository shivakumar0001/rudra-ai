// API Key Manager - Backend Service
const fs = require('fs');
const path = require('path');
const { GoogleGenerativeAI } = require('@google/generative-ai');

class ApiKeyManager {
    constructor() {
        this.envPath = path.join(__dirname, '.env');
        this.backupPath = path.join(__dirname, '.env.backup');
    }

    // Read current .env file
    readEnvFile() {
        try {
            if (fs.existsSync(this.envPath)) {
                const content = fs.readFileSync(this.envPath, 'utf8');
                const env = {};
                
                content.split('\n').forEach(line => {
                    const trimmed = line.trim();
                    if (trimmed && !trimmed.startsWith('#')) {
                        const [key, ...valueParts] = trimmed.split('=');
                        if (key && valueParts.length > 0) {
                            env[key.trim()] = valueParts.join('=').trim();
                        }
                    }
                });
                
                return env;
            }
            return {};
        } catch (error) {
            console.error('Error reading .env file:', error);
            return {};
        }
    }

    // Write updated .env file
    writeEnvFile(envData) {
        try {
            // Create backup of current .env
            if (fs.existsSync(this.envPath)) {
                fs.copyFileSync(this.envPath, this.backupPath);
                console.log('✅ Created backup of .env file');
            }

            // Build new .env content
            const lines = [
                '# AI Chatbot Pro - API Keys',
                '# Updated: ' + new Date().toISOString(),
                ''
            ];

            // Add API keys
            Object.entries(envData).forEach(([key, value]) => {
                if (value && value.trim()) {
                    lines.push(`${key}=${value.trim()}`);
                }
            });

            lines.push(''); // Empty line at end

            // Write to file
            fs.writeFileSync(this.envPath, lines.join('\n'), 'utf8');
            console.log('✅ Updated .env file successfully');
            
            return true;
        } catch (error) {
            console.error('❌ Error writing .env file:', error);
            
            // Restore backup if write failed
            if (fs.existsSync(this.backupPath)) {
                try {
                    fs.copyFileSync(this.backupPath, this.envPath);
                    console.log('🔄 Restored .env from backup');
                } catch (restoreError) {
                    console.error('❌ Failed to restore backup:', restoreError);
                }
            }
            
            return false;
        }
    }

    // Test API key with a small request
    async testGeminiApiKey(apiKey) {
        try {
            console.log('🧪 Testing Gemini API key...');
            
            if (!apiKey || !apiKey.startsWith('AIza')) {
                return {
                    success: false,
                    error: 'Invalid API key format',
                    quotaLimited: false
                };
            }

            const genAI = new GoogleGenerativeAI(apiKey);
            const model = genAI.getGenerativeModel({ model: "gemini-1.5-flash" });
            
            // Use a very small test prompt to minimize quota usage
            const result = await model.generateContent("Hi");
            const response = await result.response;
            const text = response.text();
            
            console.log('✅ API key test successful');
            return {
                success: true,
                response: text,
                quotaLimited: false
            };
            
        } catch (error) {
            console.log('❌ API key test failed:', error.message);
            
            // Check if it's a quota/rate limit error
            if (error.message.includes('429') || 
                error.message.includes('quota') || 
                error.message.includes('rate limit') ||
                error.message.includes('Too Many Requests')) {
                
                console.log('📊 API key is valid but quota-limited');
                return {
                    success: false,
                    error: 'Quota exceeded',
                    quotaLimited: true,
                    validKey: true
                };
            }
            
            // Other errors (invalid key, etc.)
            return {
                success: false,
                error: error.message,
                quotaLimited: false,
                validKey: false
            };
        }
    }

    // Update API keys with proper testing
    async updateApiKeys(newKeys) {
        try {
            console.log('🔄 Updating API keys...');
            
            // Test the new Gemini key first if provided
            if (newKeys.geminiApiKey) {
                console.log('🧪 Testing new Gemini API key before saving...');
                const testResult = await this.testGeminiApiKey(newKeys.geminiApiKey);
                
                if (!testResult.success && !testResult.quotaLimited) {
                    // Key is invalid, don't save it
                    return {
                        success: false,
                        error: `Invalid Gemini API key: ${testResult.error}`,
                        tested: true,
                        keyValid: false
                    };
                }
                
                console.log(testResult.quotaLimited ? 
                    '⚠️ New key is valid but quota-limited' : 
                    '✅ New key is valid and working');
            }
            
            // Read current environment
            const currentEnv = this.readEnvFile();
            
            // Update with new keys
            const updatedEnv = { ...currentEnv };
            
            if (newKeys.geminiApiKey) {
                updatedEnv.GEMINI_API_KEY = newKeys.geminiApiKey;
            }
            
            if (newKeys.runwayApiKey) {
                updatedEnv.RUNWAYML_API_KEY = newKeys.runwayApiKey;
            }
            
            if (newKeys.stabilityApiKey) {
                updatedEnv.STABILITY_API_KEY = newKeys.stabilityApiKey;
            }
            
            if (newKeys.pixazoApiKey) {
                updatedEnv.PIXAZO_API_KEY = newKeys.pixazoApiKey;
            }

            // Write updated .env file
            const writeSuccess = this.writeEnvFile(updatedEnv);
            
            if (writeSuccess) {
                // Update process.env for immediate use
                Object.entries(updatedEnv).forEach(([key, value]) => {
                    if (value) {
                        process.env[key] = value;
                    }
                });
                
                console.log('✅ API keys updated successfully');
                return { success: true, message: 'API keys updated successfully' };
            } else {
                throw new Error('Failed to write .env file');
            }
            
        } catch (error) {
            console.error('❌ Error updating API keys:', error);
            return { success: false, error: error.message };
        }
    }

    // Test new Gemini API key
    async testGeminiApiKey(apiKey) {
        try {
            console.log('🧪 Testing new Gemini API key...');
            
            const genAI = new GoogleGenerativeAI(apiKey);
            const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });
            
            const result = await model.generateContent("Say 'API key test successful' if you can read this.");
            const response = await result.response;
            const text = response.text();
            
            console.log('✅ Gemini API key test successful:', text);
            return { success: true, response: text };
            
        } catch (error) {
            console.error('❌ Gemini API key test failed:', error);
            
            // Check if it's a quota/rate limit issue (key is valid but has limits)
            if (error.message.includes('quota') || 
                error.message.includes('429') || 
                error.message.includes('rate limit') ||
                error.message.includes('Too Many Requests')) {
                
                console.log('⚠️ API key is valid but has quota limitations');
                return { 
                    success: true, 
                    response: 'API key is valid but has quota limitations',
                    quotaLimited: true 
                };
            }
            
            // Other errors indicate invalid key
            return { success: false, error: error.message };
        }
    }

    // Check if API quota is exceeded
    isQuotaExceeded(error) {
        const errorMessage = error.message.toLowerCase();
        return errorMessage.includes('quota') || 
               errorMessage.includes('429') || 
               errorMessage.includes('too many requests') ||
               errorMessage.includes('rate limit') ||
               errorMessage.includes('exceeded');
    }

    // Get API key status
    getApiKeyStatus() {
        const env = this.readEnvFile();
        
        return {
            gemini: {
                exists: !!env.GEMINI_API_KEY,
                masked: env.GEMINI_API_KEY ? this.maskApiKey(env.GEMINI_API_KEY) : null
            },
            runway: {
                exists: !!env.RUNWAYML_API_KEY,
                masked: env.RUNWAYML_API_KEY ? this.maskApiKey(env.RUNWAYML_API_KEY) : null
            },
            stability: {
                exists: !!env.STABILITY_API_KEY,
                masked: env.STABILITY_API_KEY ? this.maskApiKey(env.STABILITY_API_KEY) : null
            },
            pixazo: {
                exists: !!env.PIXAZO_API_KEY,
                masked: env.PIXAZO_API_KEY ? this.maskApiKey(env.PIXAZO_API_KEY) : null
            }
        };
    }

    // Mask API key for display
    maskApiKey(apiKey) {
        if (!apiKey || apiKey.length < 8) return '***';
        
        const start = apiKey.substring(0, 4);
        const end = apiKey.substring(apiKey.length - 4);
        const middle = '*'.repeat(Math.max(4, apiKey.length - 8));
        
        return `${start}${middle}${end}`;
    }

    // Reload environment variables
    reloadEnvironment() {
        try {
            // Clear require cache for dotenv
            delete require.cache[require.resolve('dotenv')];
            
            // Reload dotenv
            require('dotenv').config({ override: true });
            
            console.log('🔄 Environment variables reloaded');
            return true;
        } catch (error) {
            console.error('❌ Error reloading environment:', error);
            return false;
        }
    }

    // Create API key update notification
    createQuotaExceededResponse(originalMessage, issueType = 'general') {
        let title, explanation, recommendation;
        
        switch (issueType) {
            case 'daily_limit':
                title = '📅 **Daily API Limit Reached**';
                explanation = 'Your API key has reached its daily usage limit.';
                recommendation = `**Options to continue:**
• **Update API Key**: Enter a new API key with available credits
• **Wait for Reset**: Daily limits reset at midnight UTC (in a few hours)
• **Upgrade Plan**: Consider upgrading your API plan for higher limits`;
                break;
                
            case 'quota_exceeded':
                title = '⚡ **API Quota Exceeded**';
                explanation = 'Your API key has exceeded its usage quota.';
                recommendation = `**Options to continue:**
• **Update API Key**: Enter a new API key with available quota
• **Check Billing**: Verify your API billing status
• **Upgrade Plan**: Consider upgrading for higher quotas`;
                break;
                
            case 'billing_issue':
                title = '💳 **Billing Issue Detected**';
                explanation = 'There appears to be a billing or payment issue with your API key.';
                recommendation = `**Options to resolve:**
• **Update API Key**: Enter a new API key with valid billing
• **Check Payment**: Verify your payment method in the API console
• **Contact Support**: Reach out to API provider support`;
                break;
                
            case 'expired_key':
                title = '🔑 **API Key Expired**';
                explanation = 'Your API key has expired and is no longer valid.';
                recommendation = `**Options to continue:**
• **Update API Key**: Enter a new, valid API key
• **Renew Key**: Renew your existing key in the API console
• **Generate New**: Create a fresh API key`;
                break;
                
            default:
                title = '🔑 **API Key Issue**';
                explanation = 'There is an issue with your current API key.';
                recommendation = `**Options to resolve:**
• **Update API Key**: Enter a new, valid API key
• **Check Status**: Verify your API key status in the console
• **Try Again**: The issue might be temporary`;
        }

        return {
            response: `${title}

I received your message: "${originalMessage}"

${explanation}

${recommendation}

**Current Available Features:**
• 🎨 **Image Generation** - Still working with alternative services
• 📁 **File Management** - Upload and view basic file information
• 💾 **Chat History** - All conversations are still being saved
• 📊 **Statistics** - View your usage data

**To restore full AI chat functionality, please update your API key using the button below.**

*Your conversations are being saved and will be available when full service resumes.*`,
            quotaExceeded: true,
            showApiKeyButton: true,
            apiKeyManagerUrl: '/api-key-manager.html',
            issueType: issueType
        };
    }
}

module.exports = ApiKeyManager;