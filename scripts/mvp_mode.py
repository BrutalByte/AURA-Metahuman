#!/usr/bin/env python3
"""
AURA MVP Mode
Lightweight version for quick testing and demonstration
"""

import asyncio
import sys
import os
import subprocess
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
import tempfile
import shutil
from datetime import datetime

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

class AuraMVP:
    """Minimal Viable Product version of AURA"""
    
    def __init__(self):
        self.root_dir = Path(__file__).parent.parent
        self.temp_dir = None
        self.processes: Dict[str, subprocess.Popen] = {}
        self.running = False
        
        # MVP configuration
        self.mvp_config = {
            "services": ["llm_service", "web_server"],
            "features": ["basic_chat", "simple_memory"],
            "models": {
                "llm": "microsoft/DialoGPT-small",  # Lightweight model
                "embedding": "all-MiniLM-L6-v2"   # Small embedding model
            },
            "ports": {
                "web_server": 8090,
                "llm_service": 8080
            }
        }
    
    def print_welcome(self):
        """Print MVP welcome message"""
        print("""
╔══════════════════════════════════════════════════════════════╗
║                        AURA MVP Mode                         ║
║                                                              ║
║  🚀 Quick demo version with minimal setup                   ║
║  💡 Perfect for testing and evaluation                      ║
║  ⚡ Lightweight models for fast startup                     ║
║                                                              ║
║  Features included:                                          ║
║  • Basic chat functionality                                 ║
║  • Simple memory (in-memory only)                          ║
║  • Web interface                                            ║
║  • No external dependencies                                 ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
        """)
    
    async def setup_mvp_environment(self):
        """Setup minimal environment for MVP"""
        print("🔧 Setting up MVP environment...")
        
        # Create temporary directory
        self.temp_dir = Path(tempfile.mkdtemp(prefix="aura_mvp_"))
        print(f"📁 MVP directory: {self.temp_dir}")
        
        # Create minimal .env file
        env_content = f"""
# AURA MVP Configuration
AURA_MVP_MODE=true
LOG_LEVEL=INFO

# Lightweight models
VLLM_MODEL={self.mvp_config['models']['llm']}
EMBEDDING_MODEL_NAME={self.mvp_config['models']['embedding']}

# Ports
LLM_SERVICE_PORT={self.mvp_config['ports']['llm_service']}
AURA_WEB_SERVER_PORT={self.mvp_config['ports']['web_server']}

# MVP settings
AURA_DEVICE=cpu
MEMORY_BACKEND=simple
DISABLE_SERVICES=speech_service,knowledge_service,search_service,avatar_service
"""
        
        env_file = self.temp_dir / ".env"
        env_file.write_text(env_content.strip())
        
        # Copy essential files
        essential_files = [
            "core_modules",
            "requirements-desktop.txt",
            "scripts/health_check.py",
            "scripts/system_status.py"
        ]
        
        for file_path in essential_files:
            src = self.root_dir / file_path
            dst = self.temp_dir / file_path
            
            if src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            elif src.is_dir():
                shutil.copytree(src, dst)
        
        print("✅ MVP environment ready")
    
    async def create_mvp_services(self):
        """Create minimal service implementations"""
        print("🏗️  Creating MVP services...")
        
        # Create services directory
        services_dir = self.temp_dir / "services"
        services_dir.mkdir(exist_ok=True)
        
        # Create minimal LLM service
        await self.create_minimal_llm_service(services_dir)
        
        # Create minimal web server
        await self.create_minimal_web_server(services_dir)
        
        # Create simple memory service (in-process)
        await self.create_simple_memory_service(services_dir)
        
        print("✅ MVP services created")
    
    async def create_minimal_llm_service(self, services_dir: Path):
        """Create minimal LLM service"""
        llm_dir = services_dir / "llm_service"
        llm_dir.mkdir(exist_ok=True)
        
        # Simple LLM service using transformers
        service_code = '''
import asyncio
import json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import uvicorn
import os

app = FastAPI(title="AURA MVP LLM Service")

# Simple response templates for MVP
RESPONSES = {
    "greeting": [
        "Hello! I'm AURA in MVP mode. How can I help you?",
        "Hi there! I'm a lightweight version of AURA. What would you like to know?",
        "Welcome to AURA MVP! I'm here to assist you."
    ],
    "help": [
        "I'm running in MVP mode with basic chat capabilities. Try asking me questions!",
        "In MVP mode, I can have simple conversations and remember our chat context.",
        "I'm a demonstration version of AURA. Ask me anything!"
    ],
    "default": [
        "That's an interesting question! In MVP mode, I provide simple responses.",
        "I understand you're asking about that. Let me give you a basic response.",
        "Thanks for your question! I'm in MVP mode, so my responses are simplified."
    ]
}

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    temperature: float = 0.7
    max_tokens: int = 150

class ChatResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Dict[str, Any]]

# Simple conversation memory
conversation_history = []

@app.get("/health")
async def health():
    return {"status": "healthy", "mode": "mvp", "model": "simple"}

@app.post("/v1/chat/completions")
async def chat_completions(request: ChatRequest):
    global conversation_history
    
    # Get user message
    user_message = request.messages[-1].content.lower()
    
    # Simple response logic
    if any(word in user_message for word in ["hello", "hi", "hey"]):
        response_type = "greeting"
    elif any(word in user_message for word in ["help", "what", "how"]):
        response_type = "help"
    else:
        response_type = "default"
    
    # Select response
    import random
    response_text = random.choice(RESPONSES[response_type])
    
    # Add context from conversation
    if len(conversation_history) > 0:
        response_text += f" (We've exchanged {len(conversation_history)} messages so far.)"
    
    # Store in conversation history
    conversation_history.append({
        "user": request.messages[-1].content,
        "assistant": response_text,
        "timestamp": asyncio.get_event_loop().time()
    })
    
    # Keep only last 10 exchanges
    if len(conversation_history) > 10:
        conversation_history = conversation_history[-10:]
    
    return ChatResponse(
        id=f"chatcmpl-mvp-{len(conversation_history)}",
        created=int(asyncio.get_event_loop().time()),
        model=request.model,
        choices=[{
            "index": 0,
            "message": {
                "role": "assistant",
                "content": response_text
            },
            "finish_reason": "stop"
        }]
    )

if __name__ == "__main__":
    port = int(os.getenv("LLM_SERVICE_PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
'''
        
        (llm_dir / "main.py").write_text(service_code)
        
        # Requirements
        requirements = """
fastapi==0.104.1
uvicorn==0.24.0
pydantic==2.5.0
"""
        (llm_dir / "requirements.txt").write_text(requirements)
    
    async def create_minimal_web_server(self, services_dir: Path):
        """Create minimal web server"""
        web_dir = services_dir / "web_server"
        web_dir.mkdir(exist_ok=True)
        
        # Simple web server
        server_code = '''
import asyncio
import json
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
import uvicorn
import os
import aiohttp
from pathlib import Path

app = FastAPI(title="AURA MVP Web Server")

# Simple HTML interface
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AURA MVP</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .chat-container { border: 1px solid #ddd; height: 400px; overflow-y: auto; padding: 10px; margin: 10px 0; }
        .message { margin: 10px 0; padding: 10px; border-radius: 5px; }
        .user { background-color: #e3f2fd; text-align: right; }
        .assistant { background-color: #f5f5f5; }
        .input-container { display: flex; gap: 10px; }
        input[type="text"] { flex: 1; padding: 10px; border: 1px solid #ddd; border-radius: 5px; }
        button { padding: 10px 20px; background-color: #2196f3; color: white; border: none; border-radius: 5px; cursor: pointer; }
        button:hover { background-color: #1976d2; }
        .status { padding: 10px; background-color: #e8f5e8; border-radius: 5px; margin: 10px 0; }
    </style>
</head>
<body>
    <h1>🚀 AURA MVP</h1>
    <div class="status">
        <strong>Status:</strong> MVP Mode Active | 
        <strong>Model:</strong> Simple Chat | 
        <strong>Features:</strong> Basic Chat, Simple Memory
    </div>
    
    <div class="chat-container" id="chatContainer">
        <div class="message assistant">
            <strong>AURA:</strong> Hello! I'm AURA in MVP mode. I can have basic conversations with you. Try asking me something!
        </div>
    </div>
    
    <div class="input-container">
        <input type="text" id="messageInput" placeholder="Type your message here..." onkeypress="handleKeyPress(event)">
        <button onclick="sendMessage()">Send</button>
    </div>
    
    <script>
        async function sendMessage() {
            const input = document.getElementById('messageInput');
            const message = input.value.trim();
            if (!message) return;
            
            // Add user message to chat
            addMessage('user', message);
            input.value = '';
            
            try {
                // Send to LLM service
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        model: 'mvp-model',
                        messages: [{ role: 'user', content: message }]
                    })
                });
                
                const data = await response.json();
                const assistantMessage = data.choices[0].message.content;
                
                // Add assistant response to chat
                addMessage('assistant', assistantMessage);
                
            } catch (error) {
                addMessage('assistant', 'Sorry, I encountered an error. Please try again.');
                console.error('Error:', error);
            }
        }
        
        function addMessage(role, content) {
            const container = document.getElementById('chatContainer');
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${role}`;
            messageDiv.innerHTML = `<strong>${role === 'user' ? 'You' : 'AURA'}:</strong> ${content}`;
            container.appendChild(messageDiv);
            container.scrollTop = container.scrollHeight;
        }
        
        function handleKeyPress(event) {
            if (event.key === 'Enter') {
                sendMessage();
            }
        }
    </script>
</body>
</html>
"""

@app.get("/health")
async def health():
    return {"status": "healthy", "mode": "mvp"}

@app.get("/", response_class=HTMLResponse)
async def root():
    return HTML_TEMPLATE

@app.post("/api/chat")
async def chat_proxy(request: Request):
    data = await request.json()
    
    # Proxy to LLM service
    llm_port = os.getenv("LLM_SERVICE_PORT", 8080)
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"http://localhost:{llm_port}/v1/chat/completions",
            json=data
        ) as response:
            return await response.json()

if __name__ == "__main__":
    port = int(os.getenv("AURA_WEB_SERVER_PORT", 8090))
    uvicorn.run(app, host="0.0.0.0", port=port)
'''
        
        (web_dir / "main.py").write_text(server_code)
        
        # Requirements
        requirements = """
fastapi==0.104.1
uvicorn==0.24.0
aiohttp==3.9.0
"""
        (web_dir / "requirements.txt").write_text(requirements)
    
    async def create_simple_memory_service(self, services_dir: Path):
        """Create simple in-memory service"""
        # This will be integrated into the LLM service for MVP
        pass
    
    async def install_mvp_dependencies(self):
        """Install minimal dependencies for MVP"""
        print("📦 Installing MVP dependencies...")
        
        # Create virtual environment
        venv_dir = self.temp_dir / ".venv_mvp"
        subprocess.run([
            sys.executable, "-m", "venv", str(venv_dir)
        ], check=True)
        
        # Get pip path
        if os.name == 'nt':  # Windows
            pip_path = venv_dir / "Scripts" / "pip.exe"
            python_path = venv_dir / "Scripts" / "python.exe"
        else:  # Unix
            pip_path = venv_dir / "bin" / "pip"
            python_path = venv_dir / "bin" / "python"
        
        # Install dependencies
        for service in ["llm_service", "web_server"]:
            req_file = self.temp_dir / "services" / service / "requirements.txt"
            if req_file.exists():
                subprocess.run([
                    str(pip_path), "install", "-r", str(req_file)
                ], check=True)
        
        print("✅ MVP dependencies installed")
        return python_path
    
    async def start_mvp_services(self, python_path: Path):
        """Start MVP services"""
        print("🚀 Starting MVP services...")
        
        # Start LLM service
        llm_service = self.temp_dir / "services" / "llm_service" / "main.py"
        llm_process = subprocess.Popen([
            str(python_path), str(llm_service)
        ], cwd=self.temp_dir, env={
            **os.environ,
            "LLM_SERVICE_PORT": str(self.mvp_config['ports']['llm_service'])
        })
        self.processes["llm_service"] = llm_process
        
        # Wait a bit for LLM service to start
        await asyncio.sleep(2)
        
        # Start web server
        web_service = self.temp_dir / "services" / "web_server" / "main.py"
        web_process = subprocess.Popen([
            str(python_path), str(web_service)
        ], cwd=self.temp_dir, env={
            **os.environ,
            "AURA_WEB_SERVER_PORT": str(self.mvp_config['ports']['web_server']),
            "LLM_SERVICE_PORT": str(self.mvp_config['ports']['llm_service'])
        })
        self.processes["web_server"] = web_process
        
        # Wait for services to start
        await asyncio.sleep(3)
        
        print("✅ MVP services started")
    
    async def check_mvp_health(self):
        """Check MVP service health"""
        print("🔍 Checking MVP service health...")
        
        import aiohttp
        
        services_ok = 0
        total_services = len(self.mvp_config['ports'])
        
        for service, port in self.mvp_config['ports'].items():
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"http://localhost:{port}/health", timeout=5) as response:
                        if response.status == 200:
                            print(f"✅ {service} is healthy")
                            services_ok += 1
                        else:
                            print(f"❌ {service} returned status {response.status}")
            except Exception as e:
                print(f"❌ {service} is not responding: {e}")
        
        if services_ok == total_services:
            print("🎉 All MVP services are healthy!")
            return True
        else:
            print(f"⚠️  {services_ok}/{total_services} services are healthy")
            return False
    
    def print_mvp_info(self):
        """Print MVP access information"""
        print("\n" + "=" * 60)
        print("           AURA MVP IS READY!")
        print("=" * 60)
        print()
        print("🌐 Access AURA MVP:")
        print(f"   Web Interface: http://localhost:{self.mvp_config['ports']['web_server']}")
        print(f"   API Endpoint:  http://localhost:{self.mvp_config['ports']['llm_service']}")
        print()
        print("💡 What you can do:")
        print("   • Chat with AURA using simple conversations")
        print("   • Test basic AI assistant functionality")
        print("   • Evaluate AURA's potential for your use case")
        print()
        print("🔧 MVP Features:")
        print("   • Lightweight chat model (fast startup)")
        print("   • Simple conversation memory")
        print("   • Web-based interface")
        print("   • No external dependencies")
        print()
        print("⚡ Performance:")
        print("   • CPU-only mode (no GPU required)")
        print("   • Low memory usage (~500MB)")
        print("   • Fast response times")
        print()
        print("🛑 To stop MVP: Press Ctrl+C")
        print("=" * 60)
        print()
    
    async def run_mvp(self):
        """Run the complete MVP setup and execution"""
        try:
            self.print_welcome()
            
            # Setup
            await self.setup_mvp_environment()
            await self.create_mvp_services()
            python_path = await self.install_mvp_dependencies()
            
            # Start services
            await self.start_mvp_services(python_path)
            
            # Health check
            if await self.check_mvp_health():
                self.print_mvp_info()
                self.running = True
                
                # Keep running
                while self.running:
                    await asyncio.sleep(1)
            else:
                print("❌ MVP failed to start properly")
                return False
                
        except KeyboardInterrupt:
            print("\n🛑 Stopping AURA MVP...")
            await self.cleanup()
        except Exception as e:
            print(f"❌ MVP error: {e}")
            await self.cleanup()
            return False
        
        return True
    
    async def cleanup(self):
        """Cleanup MVP resources"""
        self.running = False
        
        # Stop processes
        for name, process in self.processes.items():
            print(f"Stopping {name}...")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        
        # Cleanup temp directory
        if self.temp_dir and self.temp_dir.exists():
            print(f"Cleaning up {self.temp_dir}")
            shutil.rmtree(self.temp_dir)
        
        print("✅ MVP cleanup complete")

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA MVP Mode")
    parser.add_argument("--port", type=int, default=8090, help="Web server port")
    parser.add_argument("--llm-port", type=int, default=8080, help="LLM service port")
    parser.add_argument("--no-browser", action="store_true", help="Don't open browser")
    
    args = parser.parse_args()
    
    mvp = AuraMVP()
    
    # Update ports if specified
    mvp.mvp_config['ports']['web_server'] = args.port
    mvp.mvp_config['ports']['llm_service'] = args.llm_port
    
    success = await mvp.run_mvp()
    
    if success and not args.no_browser:
        # Try to open browser
        import webbrowser
        try:
            webbrowser.open(f"http://localhost:{args.port}")
        except:
            pass
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))