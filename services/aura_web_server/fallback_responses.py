"""
Fallback response system for graceful degradation
Provides cached and rule-based responses when services are unavailable
"""

import json
import time
from typing import Dict, List, Any, Optional
from datetime import datetime

class FallbackResponseSystem:
    """Manages fallback responses for when services are unavailable"""
    
    def __init__(self):
        self.static_responses = self._initialize_static_responses()
        self.response_patterns = self._initialize_response_patterns()
    
    def _initialize_static_responses(self) -> Dict[str, Any]:
        """Initialize static fallback responses"""
        return {
            "models": {
                "object": "list",
                "data": [
                    {
                        "id": "aura-fallback",
                        "object": "model",
                        "created": int(time.time()),
                        "owned_by": "aura",
                        "permission": [],
                        "root": "aura-fallback",
                        "parent": None
                    }
                ]
            },
            "voices": {
                "voices": [
                    {
                        "id": "fallback-voice",
                        "name": "System Voice",
                        "language": "en",
                        "gender": "neutral",
                        "available": False,
                        "note": "Voice synthesis temporarily unavailable"
                    }
                ]
            },
            "containers": {
                "containers": [],
                "message": "Container information temporarily unavailable",
                "cached": True
            },
            "health": {
                "status": "degraded",
                "message": "System running in degraded mode",
                "timestamp": datetime.now().isoformat()
            }
        }
    
    def _initialize_response_patterns(self) -> Dict[str, List[str]]:
        """Initialize response patterns for common queries"""
        return {
            "greeting": [
                "Hello! I'm currently running in limited mode, but I'm here to help.",
                "Hi there! Some of my features are temporarily unavailable, but I can still assist you.",
                "Greetings! I'm experiencing some technical difficulties but can still help with basic tasks."
            ],
            "status_inquiry": [
                "I'm currently running in degraded mode due to some service issues.",
                "Some of my capabilities are temporarily limited, but core functions are still available.",
                "I'm experiencing some technical difficulties but am working to restore full functionality."
            ],
            "capability_question": [
                "My capabilities are currently limited. Some features like memory, voice, or web search may be unavailable.",
                "I'm running with reduced functionality right now. Basic chat and text processing are still available.",
                "Several of my advanced features are temporarily offline, but I can still help with basic questions and tasks."
            ],
            "error_explanation": [
                "I'm experiencing technical difficulties with some of my services.",
                "Some of my backend services are temporarily unavailable.",
                "I'm currently running in safe mode while my systems recover."
            ],
            "help_request": [
                "I can still help with basic questions and text-based tasks, though some advanced features are limited.",
                "While some features are unavailable, I can still assist with general questions and simple tasks.",
                "I'm here to help! Though some capabilities are limited, I can still provide basic assistance."
            ]
        }
    
    def get_static_response(self, endpoint: str) -> Optional[Dict[str, Any]]:
        """Get static fallback response for an endpoint"""
        return self.static_responses.get(endpoint)
    
    def get_chat_fallback(self, message: str, degraded_features: List[str] = None) -> Dict[str, Any]:
        """Generate fallback chat response based on message content and degraded features"""
        message_lower = message.lower()
        
        # Determine response category
        if any(word in message_lower for word in ["hello", "hi", "hey", "greetings"]):
            category = "greeting"
        elif any(word in message_lower for word in ["status", "how are you", "what's wrong"]):
            category = "status_inquiry"
        elif any(word in message_lower for word in ["can you", "what can", "capabilities", "features"]):
            category = "capability_question"
        elif any(word in message_lower for word in ["error", "problem", "issue", "broken"]):
            category = "error_explanation"
        elif any(word in message_lower for word in ["help", "assist", "support"]):
            category = "help_request"
        else:
            category = "status_inquiry"  # Default
        
        # Get base response
        responses = self.response_patterns.get(category, self.response_patterns["status_inquiry"])
        base_response = responses[hash(message) % len(responses)]
        
        # Add specific degradation information
        if degraded_features:
            feature_names = {
                "contextual_chat": "conversation memory",
                "voice_input": "voice recognition",
                "voice_output": "voice synthesis",
                "memory_search": "memory search",
                "knowledge_queries": "knowledge graph",
                "web_search": "web search",
                "avatar_display": "avatar display"
            }
            
            degraded_names = [feature_names.get(f, f) for f in degraded_features]
            if degraded_names:
                base_response += f" Currently unavailable: {', '.join(degraded_names)}."
        
        return {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": base_response
                },
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": len(message.split()),
                "completion_tokens": len(base_response.split()),
                "total_tokens": len(message.split()) + len(base_response.split())
            },
            "model": "aura-fallback",
            "object": "chat.completion",
            "created": int(time.time()),
            "id": f"fallback-{int(time.time())}-{hash(message) % 10000}",
            "degraded": True,
            "fallback_reason": "service_unavailable"
        }
    
    def get_memory_fallback(self, query: str) -> Dict[str, Any]:
        """Generate fallback response for memory queries"""
        return {
            "results": [],
            "message": "Memory search is temporarily unavailable. Please try again later.",
            "degraded": True,
            "fallback": True
        }
    
    def get_knowledge_fallback(self, query: str) -> Dict[str, Any]:
        """Generate fallback response for knowledge queries"""
        return {
            "nodes": [],
            "relationships": [],
            "message": "Knowledge graph queries are temporarily unavailable.",
            "degraded": True,
            "fallback": True
        }
    
    def get_search_fallback(self, query: str) -> Dict[str, Any]:
        """Generate fallback response for search queries"""
        return {
            "results": [],
            "message": "Web search is temporarily unavailable. Please try again later.",
            "degraded": True,
            "fallback": True
        }
    
    def get_voice_synthesis_fallback(self, text: str) -> Dict[str, Any]:
        """Generate fallback response for voice synthesis"""
        return {
            "audio_url": None,
            "message": "Voice synthesis is temporarily unavailable.",
            "text": text,
            "degraded": True,
            "fallback": True
        }
    
    def get_container_fallback(self) -> Dict[str, Any]:
        """Generate fallback response for container queries"""
        return {
            "containers": [],
            "message": "Container information is temporarily unavailable.",
            "degraded": True,
            "fallback": True
        }

# Global fallback system instance
fallback_system = FallbackResponseSystem()