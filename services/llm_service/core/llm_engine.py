# LLM Engine module for AURA LLM Service
import os
import json
import logging
from typing import Dict, List, Optional, Union, Any

import tiktoken
from pydantic import BaseModel

# Configure logging
logger = logging.getLogger("llm_service.engine")

# Environment variables
ENCODING_NAME = os.environ.get("TIKTOKEN_ENCODING", "cl100k_base")
CONTEXT_TOKEN_LIMIT = int(os.environ.get("LLM_CONTEXT_TOKEN_LIMIT", "3000"))

# Initialize tiktoken encoding
try:
    encoding = tiktoken.get_encoding(ENCODING_NAME)
    logger.info(f"Loaded tiktoken encoding: {ENCODING_NAME}")
except Exception as e:
    logger.error(f"Failed to load tiktoken encoding: {e}")
    encoding = None

# Pydantic models
class Message(BaseModel):
    role: str
    content: str
    name: Optional[str] = None

class FunctionCall(BaseModel):
    name: str
    arguments: str

class ToolCall(BaseModel):
    id: str
    type: str = "function"
    function: FunctionCall

class ChatCompletionChoice(BaseModel):
    index: int
    message: Dict[str, Any]
    finish_reason: str

class ChatCompletionRequest(BaseModel):
    messages: List[Message]
    model: str
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    stream: Optional[bool] = False
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Union[str, Dict[str, Any]]] = None

class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[ChatCompletionChoice]
    usage: Dict[str, int]

# Token counting functions
def count_tokens(text: str) -> int:
    """Count the number of tokens in a text string."""
    if not encoding:
        return len(text) // 4  # Rough estimate if tiktoken not available
    return len(encoding.encode(text))

def count_tokens_for_messages(messages: List[Message]) -> int:
    """Count tokens for a list of messages."""
    total = 0
    for msg in messages:
        # Count tokens in the message content
        total += count_tokens(msg.content)
        # Add overhead for message format (role, etc.)
        total += 4  # Approximate overhead per message
    # Add tokens for overall formatting
    total += 2  # Approximate overhead for the entire messages array
    return total

# Message formatting functions
def format_messages_for_model(messages: List[Message], model_name: str) -> List[Dict[str, Any]]:
    """Format messages for the specific model."""
    formatted_messages = []
    
    for msg in messages:
        formatted_msg = {"role": msg.role, "content": msg.content}
        if msg.name:
            formatted_msg["name"] = msg.name
        formatted_messages.append(formatted_msg)
    
    return formatted_messages

# Response processing functions
def process_llm_response(response: Dict[str, Any]) -> ChatCompletionResponse:
    """Process the raw LLM response into a standardized format."""
    # Extract the relevant information from the response
    choices = []
    for idx, choice in enumerate(response.get("choices", [])):
        message = choice.get("message", {})
        choices.append(ChatCompletionChoice(
            index=idx,
            message=message,
            finish_reason=choice.get("finish_reason", "stop")
        ))
    
    # Create the standardized response
    return ChatCompletionResponse(
        id=response.get("id", ""),
        created=response.get("created", 0),
        model=response.get("model", ""),
        choices=choices,
        usage=response.get("usage", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
    )

# Tool handling functions
def prepare_tool_calls(tools: List[Dict[str, Any]], tool_choice: Optional[Union[str, Dict[str, Any]]]) -> Dict[str, Any]:
    """Prepare tool calls configuration for the LLM request."""
    tool_config = {}
    
    if tools:
        tool_config["tools"] = tools
        
        if tool_choice:
            tool_config["tool_choice"] = tool_choice
    
    return tool_config