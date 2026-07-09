import httpx
import json
import logging
from typing import AsyncGenerator, Union

logger = logging.getLogger("emergentintegrations")

class UserMessage:
    def __init__(self, text: str):
        self.text = text

class TextDelta:
    def __init__(self, content: str):
        self.content = content

class StreamDone:
    pass

class LlmChat:
    def __init__(self, api_key: str, session_id: str = None, system_message: str = None):
        self.api_key = api_key
        self.session_id = session_id
        self.system_message = system_message
        self.provider = "anthropic"
        self.model = "claude-sonnet-4-5-20250929"

    def with_model(self, provider: str, model: str):
        self.provider = provider
        self.model = model
        return self

    async def send_message(self, message: UserMessage) -> str:
        # Call the platform LLM proxy endpoint
        url = "https://integrations.emergentagent.com/llm/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        # Format in standard chat completions format
        messages = []
        if self.system_message:
            messages.append({"role": "system", "content": self.system_message})
        messages.append({"role": "user", "content": message.text})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "provider": self.provider,
            "session_id": self.session_id
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload, headers=headers, timeout=60.0)
                if response.status_code == 200:
                    data = response.json()
                    # Try extracting content OpenAI-style
                    return data["choices"][0]["message"]["content"]
                else:
                    # Fallback to direct Anthropic/OpenAI if key is standard
                    return await self._fallback_direct(message)
            except Exception as e:
                logger.error(f"Mock LlmChat failed calling proxy: {e}")
                return await self._fallback_direct(message)

    async def stream_message(self, message: UserMessage) -> AsyncGenerator[Union[TextDelta, StreamDone], None]:
        url = "https://integrations.emergentagent.com/llm/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        messages = []
        if self.system_message:
            messages.append({"role": "system", "content": self.system_message})
        messages.append({"role": "user", "content": message.text})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "provider": self.provider,
            "session_id": self.session_id
        }
        
        success = False
        try:
            async with httpx.AsyncClient() as client:
                async with client.stream("POST", url, json=payload, headers=headers, timeout=60.0) as response:
                    if response.status_code == 200:
                        success = True
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data_str = line[6:].strip()
                                if data_str == "[DONE]":
                                    yield StreamDone()
                                    break
                                try:
                                    chunk = json.loads(data_str)
                                    delta = chunk["choices"][0]["delta"].get("content", "")
                                    if delta:
                                        yield TextDelta(content=delta)
                                except Exception:
                                    pass
                        yield StreamDone()
        except Exception as e:
            logger.error(f"Mock LlmChat stream failed: {e}")
            
        if not success:
            # Fallback to direct stream
            async for ev in self._fallback_direct_stream(message):
                yield ev

    async def _fallback_direct(self, message: UserMessage) -> str:
        # Fallback to direct API if they provided standard keys
        if self.api_key and self.api_key.startswith("sk-ant-"):
            # Anthropic
            url = "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            system = self.system_message or ""
            payload = {
                "model": "claude-3-5-sonnet-20241022",
                "messages": [{"role": "user", "content": message.text}],
                "max_tokens": 4000
            }
            if system:
                payload["system"] = system
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, headers=headers)
                data = resp.json()
                return data["content"][0]["text"]
        else:
            # OpenAI
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            messages = []
            if self.system_message:
                messages.append({"role": "system", "content": self.system_message})
            messages.append({"role": "user", "content": message.text})
            payload = {
                "model": "gpt-4o-mini",
                "messages": messages
            }
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, headers=headers)
                data = resp.json()
                return data["choices"][0]["message"]["content"]

    async def _fallback_direct_stream(self, message: UserMessage) -> AsyncGenerator[Union[TextDelta, StreamDone], None]:
        if self.api_key and self.api_key.startswith("sk-ant-"):
            # Anthropic streaming
            url = "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            system = self.system_message or ""
            payload = {
                "model": "claude-3-5-sonnet-20241022",
                "messages": [{"role": "user", "content": message.text}],
                "max_tokens": 4000,
                "stream": True
            }
            if system:
                payload["system"] = system
            async with httpx.AsyncClient() as client:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                event = json.loads(line[6:])
                                if event.get("type") == "content_block_delta":
                                    delta_text = event["delta"].get("text", "")
                                    yield TextDelta(content=delta_text)
                                elif event.get("type") == "message_stop":
                                    yield StreamDone()
                                    break
                            except Exception:
                                pass
        else:
            # OpenAI streaming
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            messages = []
            if self.system_message:
                messages.append({"role": "system", "content": self.system_message})
            messages.append({"role": "user", "content": message.text})
            payload = {
                "model": "gpt-4o-mini",
                "messages": messages,
                "stream": True
            }
            async with httpx.AsyncClient() as client:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                yield StreamDone()
                                break
                            try:
                                chunk = json.loads(data_str)
                                delta = chunk["choices"][0]["delta"].get("content", "")
                                if delta:
                                    yield TextDelta(content=delta)
                            except Exception:
                                pass
