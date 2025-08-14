# AURA User Guide

## Welcome to AURA

AURA (Advanced Unified Responsive Assistant) is your personal AI assistant that runs entirely on your local machine, ensuring complete privacy and control over your data.

## Table of Contents

1. [Getting Started](#getting-started)
2. [Installation](#installation)
3. [First Time Setup](#first-time-setup)
4. [Using AURA](#using-aura)
5. [Features](#features)
6. [Troubleshooting](#troubleshooting)
7. [Advanced Configuration](#advanced-configuration)

## Getting Started

### What is AURA?

AURA is a comprehensive AI assistant that provides:

- **💬 Intelligent Chat**: Natural language conversations with advanced AI
- **🎤 Voice Interaction**: Speech recognition and text-to-speech capabilities
- **🧠 Memory System**: Remembers your preferences and conversation history
- **🔍 Knowledge Base**: Access to structured knowledge and web search
- **🔒 Complete Privacy**: All processing happens locally on your machine

### System Requirements

**Minimum Requirements:**
- **OS**: Windows 10+, macOS 10.15+, or Linux (Ubuntu 20.04+)
- **RAM**: 8GB (16GB recommended)
- **Storage**: 20GB free space
- **CPU**: 4-core processor (8-core recommended)

**Recommended for Optimal Performance:**
- **GPU**: NVIDIA GPU with 8GB+ VRAM (for faster AI responses)
- **RAM**: 32GB
- **Storage**: SSD with 50GB+ free space
- **CPU**: 8+ core processor

## Installation

### Option 1: One-Click Installation (Recommended)

1. **Download AURA**
   ```bash
   git clone https://github.com/aura/aura.git
   cd aura
   ```

2. **Run Setup Script**
   ```bash
   # Linux/macOS
   ./scripts/one_click_setup.sh
   
   # Windows
   scripts\one_click_setup.bat
   ```

3. **Start AURA**
   ```bash
   # Linux/macOS
   ./scripts/start_aura.sh
   
   # Windows
   scripts\start_aura.bat
   ```

### Option 2: Docker Installation

1. **Install Docker**
   - Download from [docker.com](https://docker.com)
   - Follow installation instructions for your OS

2. **Start AURA**
   ```bash
   docker-compose up -d
   ```

3. **Access AURA**
   - Open your browser to `http://localhost:8000`

### Option 3: Manual Installation

See the [Installation Guide](installation.md) for detailed manual setup instructions.

## First Time Setup

### 1. Initial Configuration

When you first start AURA, you'll see the setup wizard:

1. **Welcome Screen**: Introduction to AURA
2. **System Check**: Verify your system meets requirements
3. **AI Models**: Download and configure AI models
4. **User Account**: Create your admin account
5. **Preferences**: Set your initial preferences
6. **Completion**: Setup complete!

### 2. Creating Your Account

1. **Username**: Choose a unique username
2. **Email**: Your email address (for account recovery)
3. **Password**: Strong password (8+ characters)
4. **Full Name**: Your display name

### 3. Initial Preferences

- **Language**: Select your preferred language
- **Voice**: Choose your preferred voice for TTS
- **Theme**: Light or dark mode
- **Privacy**: Configure data retention settings

## Using AURA

### Web Interface

Access AURA through your web browser at `http://localhost:8000`

#### Main Interface Components

1. **Chat Area**: Main conversation interface
2. **Sidebar**: Navigation and settings
3. **Voice Controls**: Microphone and speaker controls
4. **Status Bar**: System status and notifications

#### Starting a Conversation

1. **Text Chat**:
   - Type your message in the chat input
   - Press Enter or click Send
   - AURA will respond with text

2. **Voice Chat**:
   - Click the microphone button
   - Speak your message
   - AURA will respond with voice

#### Example Conversations

**Getting Information**:
```
You: What's the weather like today?
AURA: I don't have access to real-time weather data, but I can help you find weather information. Would you like me to search for weather services you can use?
```

**Task Management**:
```
You: Remind me to call John at 3 PM
AURA: I've noted that you want to call John at 3 PM. I'll help you remember when the time comes.
```

**Learning and Memory**:
```
You: I prefer Python for programming
AURA: I've noted that you prefer Python for programming. I'll keep this in mind for future coding discussions.
```

### Desktop Application

Launch the desktop app for a native experience:

```bash
python desktop_app.py
```

Features:
- **System Tray Integration**: Quick access from system tray
- **Keyboard Shortcuts**: Global hotkeys for quick access
- **Offline Mode**: Works without internet connection
- **Native Notifications**: System notifications for important updates

### Voice Commands

AURA supports natural voice commands:

- **"Hey AURA"**: Wake word to start listening
- **"Stop listening"**: Stop voice input
- **"Repeat that"**: Repeat the last response
- **"Speak slower/faster"**: Adjust speech speed
- **"Switch to text mode"**: Disable voice responses

## Features

### 1. Intelligent Conversations

AURA uses advanced language models to provide:

- **Natural Responses**: Human-like conversation
- **Context Awareness**: Remembers conversation history
- **Multi-turn Dialogue**: Complex, ongoing conversations
- **Code Assistance**: Help with programming and technical tasks

**Example**:
```
You: I'm working on a Python web app
AURA: That sounds interesting! What kind of web app are you building? Are you using a specific framework like Flask or Django?

You: It's a Flask app for managing tasks
AURA: Great choice! Flask is excellent for task management apps. Are you looking for help with the database design, user authentication, or the task management logic?
```

### 2. Memory System

AURA remembers important information:

- **Personal Preferences**: Your likes, dislikes, and preferences
- **Conversation History**: Previous discussions and context
- **Learning**: Adapts to your communication style
- **Facts**: Important information you share

**Managing Memory**:
- View stored memories in Settings > Memory
- Delete specific memories if needed
- Export your memory data
- Configure memory retention settings

### 3. Knowledge Base

Access structured knowledge:

- **Built-in Knowledge**: Pre-loaded information on various topics
- **Web Search**: Search the internet for current information
- **Document Processing**: Upload and analyze documents
- **Knowledge Graphs**: Visual representation of connected information

### 4. Voice Capabilities

Full voice interaction:

- **Speech Recognition**: Accurate speech-to-text
- **Text-to-Speech**: Natural-sounding voice responses
- **Voice Cloning**: Train AURA to use your voice (optional)
- **Multiple Languages**: Support for various languages

**Voice Settings**:
- Adjust speech speed and pitch
- Choose from different voices
- Configure noise cancellation
- Set voice activation sensitivity

### 5. Privacy Controls

Complete control over your data:

- **Local Processing**: All data stays on your machine
- **Data Export**: Export all your data anytime
- **Selective Deletion**: Delete specific conversations or memories
- **Encryption**: All stored data is encrypted
- **No Tracking**: No analytics or tracking

## Troubleshooting

### Common Issues

#### AURA Won't Start

**Symptoms**: Error messages when starting AURA

**Solutions**:
1. Check system requirements
2. Verify Docker is running (if using Docker)
3. Check port 8000 isn't in use
4. Review logs in `logs/` directory

```bash
# Check if port 8000 is in use
netstat -an | grep 8000

# View logs
tail -f logs/aura.log
```

#### Slow Responses

**Symptoms**: AURA takes a long time to respond

**Solutions**:
1. Check available RAM and CPU usage
2. Consider using GPU acceleration
3. Reduce model size in settings
4. Close other resource-intensive applications

#### Voice Not Working

**Symptoms**: Voice input/output not functioning

**Solutions**:
1. Check microphone and speaker permissions
2. Verify audio devices are working
3. Test with different browsers (for web interface)
4. Check audio settings in AURA preferences

#### Memory Issues

**Symptoms**: AURA doesn't remember previous conversations

**Solutions**:
1. Check memory settings are enabled
2. Verify database connectivity
3. Check available disk space
4. Review memory retention settings

### Getting Help

1. **Documentation**: Check this guide and other docs
2. **Logs**: Review log files for error messages
3. **Community**: Join our Discord community
4. **Issues**: Report bugs on GitHub
5. **Health Check**: Use the built-in system health check

```bash
# Run health check
python scripts/health_check.py
```

## Advanced Configuration

### Configuration Files

AURA uses YAML configuration files in the `config/` directory:

- `webserver_config.yaml`: Web server settings
- `llm_config.yaml`: Language model configuration
- `speech_config.yaml`: Voice settings
- `memory_config.yaml`: Memory system settings
- `knowledge_config.yaml`: Knowledge base settings

### Environment Variables

Key environment variables:

```bash
# Core settings
export AURA_ENVIRONMENT=production
export AURA_LOG_LEVEL=INFO
export AURA_DEVICE=cuda  # or 'cpu'

# Model settings
export VLLM_MODEL=llama-2-7b-chat
export WHISPER_MODEL=base

# Database settings
export NEO4J_PASSWORD=your_secure_password
```

### Performance Tuning

#### GPU Optimization

```yaml
# llm_config.yaml
model:
  device: cuda
  gpu_memory_fraction: 0.8
  tensor_parallel_size: 1
  max_model_len: 4096
```

#### Memory Optimization

```yaml
# memory_config.yaml
vector_store:
  collection_size: 10000
  embedding_dim: 384
  index_type: IVF_FLAT
  nprobe: 10
```

#### CPU Optimization

```yaml
# webserver_config.yaml
server:
  workers: 4
  max_requests: 1000
  timeout: 30
```

### Custom Models

#### Adding Custom LLM Models

1. **Download Model**: Place model files in `models/` directory
2. **Update Configuration**:
   ```yaml
   # llm_config.yaml
   models:
     my-custom-model:
       path: ./models/my-custom-model
       type: llama
       context_length: 4096
   ```
3. **Restart AURA**: Restart to load the new model

#### Custom Voice Models

1. **Prepare Voice Data**: Record voice samples
2. **Train Model**: Use provided training scripts
3. **Configure Voice**:
   ```yaml
   # speech_config.yaml
   tts:
     custom_voices:
       my_voice:
         path: ./models/voices/my_voice
         language: en
   ```

### API Integration

#### Using the REST API

```python
import requests

# Chat with AURA
response = requests.post('http://localhost:8000/api/v1/llm/chat', 
    json={
        'messages': [{'role': 'user', 'content': 'Hello!'}]
    },
    headers={'X-API-Key': 'your-api-key'}
)

print(response.json())
```

#### WebSocket Integration

```javascript
const ws = new WebSocket('ws://localhost:8000/ws');

ws.onopen = () => {
    ws.send(JSON.stringify({
        type: 'chat',
        message: 'Hello AURA!'
    }));
};

ws.onmessage = (event) => {
    const response = JSON.parse(event.data);
    console.log('AURA:', response.message);
};
```

### Backup and Recovery

#### Creating Backups

```bash
# Backup all data
python scripts/backup.py --full

# Backup specific components
python scripts/backup.py --memory
python scripts/backup.py --knowledge
python scripts/backup.py --config
```

#### Restoring from Backup

```bash
# Restore full backup
python scripts/restore.py --backup-file backup_20240115.tar.gz

# Restore specific component
python scripts/restore.py --memory --backup-file memory_backup.tar.gz
```

### Security Settings

#### User Management

```bash
# Create new user
python scripts/manage_users.py create --username newuser --email user@example.com

# List users
python scripts/manage_users.py list

# Delete user
python scripts/manage_users.py delete --username olduser
```

#### API Key Management

```bash
# Create API key
python scripts/manage_api_keys.py create --name "My App" --permissions read,write

# List API keys
python scripts/manage_api_keys.py list

# Revoke API key
python scripts/manage_api_keys.py revoke --key-id abc123
```

## Tips and Best Practices

### Getting the Most from AURA

1. **Be Specific**: Provide clear, detailed questions for better responses
2. **Use Context**: Reference previous conversations for continuity
3. **Set Preferences**: Tell AURA your preferences to personalize responses
4. **Regular Backups**: Backup your data regularly
5. **Keep Updated**: Update AURA regularly for new features and improvements

### Privacy Best Practices

1. **Review Memory**: Regularly review stored memories
2. **Secure Access**: Use strong passwords and API keys
3. **Network Security**: Keep AURA behind a firewall
4. **Data Retention**: Configure appropriate data retention policies
5. **Regular Audits**: Review access logs and usage patterns

### Performance Tips

1. **Close Unused Apps**: Free up system resources
2. **Use SSD Storage**: Faster storage improves performance
3. **GPU Acceleration**: Use GPU for faster AI processing
4. **Regular Maintenance**: Clean up old logs and temporary files
5. **Monitor Resources**: Keep an eye on CPU, memory, and disk usage

## Support and Community

### Getting Help

- **Documentation**: Comprehensive guides and references
- **Community Forum**: Connect with other AURA users
- **Discord Server**: Real-time chat and support
- **GitHub Issues**: Report bugs and request features
- **Email Support**: Direct support for critical issues

### Contributing

AURA is open source! You can contribute by:

- **Reporting Bugs**: Help us identify and fix issues
- **Suggesting Features**: Share ideas for improvements
- **Contributing Code**: Submit pull requests
- **Writing Documentation**: Help improve our guides
- **Sharing Knowledge**: Help other users in the community

### Stay Updated

- **Release Notes**: Check for new features and fixes
- **Newsletter**: Subscribe for updates and tips
- **Social Media**: Follow us for news and updates
- **Blog**: Read about AURA development and AI topics

---

Welcome to the future of personal AI assistance! Enjoy using AURA and remember - your privacy and control are our top priorities. 🚀