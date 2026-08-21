"""MARVIS AI Provider Architecture"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, AsyncGenerator, Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

import httpx

from backend.core.config import settings


@dataclass
class ChatMessage:
    """Chat message"""
    role: Literal["system", "user", "assistant"]
    content: str
    name: str | None = None


@dataclass
class ChatResponse:
    """Chat response from provider"""
    content: str
    model: str
    provider: str
    finish_reason: str | None = None
    usage: dict[str, int] | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class ModelInfo:
    """Model information"""
    name: str
    provider: str
    capabilities: list[str]
    context_length: int | None = None
    size: int | None = None
    modified_at: datetime | None = None


class AIProvider(ABC):
    """Abstract AI provider interface"""
    
    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name"""
        pass
    
    @abstractmethod
    def health(self) -> bool:
        """Check if provider is available"""
        pass
    
    @abstractmethod
    def list_models(self) -> list[ModelInfo]:
        """List available models"""
        pass
    
    @abstractmethod
    def chat(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Synchronous chat completion"""
        pass
    
    @abstractmethod
    async def chat_async(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Async chat completion"""
        pass
    
    @abstractmethod
    async def stream(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion"""
        pass
    
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings (optional)"""
        raise NotImplementedError("Embeddings not supported by this provider")


class OllamaProvider(AIProvider):
    """Ollama local AI provider"""
    
    def __init__(self, config: dict[str, Any] | None = None):
        super().__init__(config)
        self.base_url = self.config.get("url", settings.OLLAMA_URL).rstrip("/")
        self.default_model = self.config.get("model", settings.OLLAMA_MODEL)
        self.timeout = self.config.get("timeout", settings.MODEL_TIMEOUT)
    
    @property
    def name(self) -> str:
        return "ollama"
    
    def health(self) -> bool:
        """Check Ollama availability"""
        try:
            request = Request(f"{self.base_url}/api/tags", method="GET")
            with urlopen(request, timeout=5) as response:
                return response.status == 200
        except (OSError, URLError):
            return False
    
    def list_models(self) -> list[ModelInfo]:
        """List Ollama models"""
        try:
            request = Request(f"{self.base_url}/api/tags", method="GET")
            with urlopen(request, timeout=5) as response:
                data = json.loads(response.read())
            
            models = []
            for item in data.get("models", []):
                models.append(ModelInfo(
                    name=item.get("name", "unknown"),
                    provider="ollama",
                    capabilities=["chat", "completion"],
                    size=item.get("size"),
                    modified_at=datetime.fromisoformat(item["modified_at"].replace("Z", "+00:00"))
                    if item.get("modified_at") else None
                ))
            return models
        except (OSError, URLError, ValueError, json.JSONDecodeError):
            return []
    
    def chat(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Synchronous chat with Ollama"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "stream": False,
            "options": {
                "temperature": temperature,
            }
        }
        
        if max_tokens:
            request_body["options"]["num_predict"] = max_tokens
        
        request = Request(
            f"{self.base_url}/api/chat",
            method="POST",
            data=json.dumps(request_body).encode(),
            headers={"Content-Type": "application/json"}
        )
        
        with urlopen(request, timeout=self.timeout) as response:
            data = json.loads(response.read())
        
        return ChatResponse(
            content=data.get("message", {}).get("content", ""),
            model=model,
            provider="ollama",
            finish_reason=data.get("done_reason"),
            metadata=data
        )
    
    async def chat_async(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Async chat with Ollama"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "stream": False,
            "options": {
                "temperature": temperature,
            }
        }
        
        if max_tokens:
            request_body["options"]["num_predict"] = max_tokens
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json=request_body
            )
            response.raise_for_status()
            data = response.json()
        
        return ChatResponse(
            content=data.get("message", {}).get("content", ""),
            model=model,
            provider="ollama",
            finish_reason=data.get("done_reason"),
            metadata=data
        )
    
    async def stream(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat with Ollama"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "stream": True,
            "options": {
                "temperature": temperature,
            }
        }
        
        if max_tokens:
            request_body["options"]["num_predict"] = max_tokens
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=request_body
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if content := data.get("message", {}).get("content"):
                                yield content
                        except json.JSONDecodeError:
                            continue


class OpenAIProvider(AIProvider):
    """OpenAI cloud provider"""
    
    def __init__(self, config: dict[str, Any] | None = None):
        super().__init__(config)
        self.api_key = self.config.get("api_key") or settings.OPENAI_API_KEY
        self.default_model = self.config.get("model", settings.OPENAI_MODEL)
        self.timeout = self.config.get("timeout", 60)
        
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
    
    @property
    def name(self) -> str:
        return "openai"
    
    def health(self) -> bool:
        """Check OpenAI availability"""
        try:
            request = Request(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {self.api_key}"}
            )
            with urlopen(request, timeout=5) as response:
                return response.status == 200
        except (OSError, URLError):
            return False
    
    def list_models(self) -> list[ModelInfo]:
        """List OpenAI models"""
        # Simplified - in production would call API
        return [
            ModelInfo(name="gpt-4", provider="openai", capabilities=["chat"], context_length=8192),
            ModelInfo(name="gpt-4-turbo", provider="openai", capabilities=["chat"], context_length=128000),
            ModelInfo(name="gpt-3.5-turbo", provider="openai", capabilities=["chat"], context_length=16385),
        ]
    
    def chat(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Synchronous chat with OpenAI"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "temperature": temperature,
        }
        
        if max_tokens:
            request_body["max_tokens"] = max_tokens
        
        request = Request(
            "https://api.openai.com/v1/chat/completions",
            method="POST",
            data=json.dumps(request_body).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
        )
        
        with urlopen(request, timeout=self.timeout) as response:
            data = json.loads(response.read())
        
        choice = data["choices"][0]
        return ChatResponse(
            content=choice["message"]["content"],
            model=data["model"],
            provider="openai",
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage")
        )
    
    async def chat_async(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> ChatResponse:
        """Async chat with OpenAI"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "temperature": temperature,
        }
        
        if max_tokens:
            request_body["max_tokens"] = max_tokens
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                json=request_body,
                headers={"Authorization": f"Bearer {self.api_key}"}
            )
            response.raise_for_status()
            data = response.json()
        
        choice = data["choices"][0]
        return ChatResponse(
            content=choice["message"]["content"],
            model=data["model"],
            provider="openai",
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage")
        )
    
    async def stream(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat with OpenAI"""
        model = model or self.default_model
        
        request_body = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "temperature": temperature,
            "stream": True
        }
        
        if max_tokens:
            request_body["max_tokens"] = max_tokens
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                "https://api.openai.com/v1/chat/completions",
                json=request_body,
                headers={"Authorization": f"Bearer {self.api_key}"}
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            if content := data["choices"][0]["delta"].get("content"):
                                yield content
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue


class ModelRouter:
    """Intelligent model routing based on task"""
    
    def __init__(self):
        self.providers: dict[str, AIProvider] = {}
        self._init_providers()
    
    def _init_providers(self):
        """Initialize available providers"""
        # Always try to add Ollama
        try:
            ollama = OllamaProvider()
            if ollama.health():
                self.providers["ollama"] = ollama
        except Exception:
            pass
        
        # Add OpenAI if enabled and configured
        if settings.CLOUD_AI_ENABLED and settings.OPENAI_API_KEY:
            try:
                openai = OpenAIProvider()
                if openai.health():
                    self.providers["openai"] = openai
            except Exception:
                pass
    
    def get_provider(self, provider_name: str | None = None) -> AIProvider:
        """Get specific provider or default"""
        if settings.LOCAL_ONLY_MODE:
            if "ollama" not in self.providers:
                raise RuntimeError("Local-only mode is enabled but Ollama is not available")
            return self.providers["ollama"]
        
        if provider_name and provider_name in self.providers:
            return self.providers[provider_name]
        
        # Default to Ollama if available, otherwise first available
        if "ollama" in self.providers:
            return self.providers["ollama"]
        
        if not self.providers:
            raise RuntimeError("No AI providers available")
        
        return next(iter(self.providers.values()))
    
    def route_for_task(self, task_type: str) -> AIProvider:
        """Route to appropriate provider based on task type"""
        # Task-specific routing logic
        task_preferences = {
            "coding": ["ollama", "openai"],
            "medical": ["ollama"],  # Prefer local for medical
            "security": ["ollama"],  # Prefer local for security
            "general": ["ollama", "openai"],
            "research": ["openai", "ollama"],
        }
        
        if settings.LOCAL_ONLY_MODE:
            return self.get_provider("ollama")
        
        preferred = task_preferences.get(task_type, ["ollama", "openai"])
        for prov in preferred:
            if prov in self.providers:
                return self.providers[prov]
        
        return self.get_provider()
    
    def list_all_models(self) -> list[ModelInfo]:
        """List models from all providers"""
        models = []
        for provider in self.providers.values():
            try:
                models.extend(provider.list_models())
            except Exception:
                continue
        return models


# Global router instance
model_router = ModelRouter()
