from typing import Any, Dict, List, Optional
import json
import openai
import anthropic
from google import genai
from google.genai import types
from src.config.settings import settings

class LLMProvider:
    def __init__(self):
        self.provider = settings.llm.provider
        if self.provider == "openai":
            if not settings.llm.openai_api_key:
                raise ValueError("OPENAI_API_KEY is not set.")
            self.client = openai.Client(api_key=settings.llm.openai_api_key)
            self.model = settings.llm.openai_model
        elif self.provider == "anthropic":
            if not settings.llm.anthropic_api_key:
                raise ValueError("ANTHROPIC_API_KEY is not set.")
            self.client = anthropic.Client(api_key=settings.llm.anthropic_api_key)
            self.model = settings.llm.anthropic_model
        elif self.provider == "ollama":
            self.client = openai.Client(
                base_url=f"{settings.llm.ollama_base_url}/v1",
                api_key="ollama" # required but ignored
            )
            self.model = settings.llm.ollama_model
        elif self.provider == "grok":
            if not settings.llm.grok_api_key:
                raise ValueError("GROK_API_KEY is not set.")
            self.client = openai.Client(
                api_key=settings.llm.grok_api_key,
                base_url="https://api.x.ai/v1"
            )
            self.model = settings.llm.grok_model
        elif self.provider == "gemini":
            if not settings.llm.gemini_api_key:
                raise ValueError("GEMINI_API_KEY is not set.")
            self.client = genai.Client(api_key=settings.llm.gemini_api_key)
            self.model = settings.llm.gemini_model
            
            # Initialize Grok fallback client
            if settings.llm.grok_api_key:
                self._grok_client = openai.Client(
                    api_key=settings.llm.grok_api_key, 
                    base_url="https://api.x.ai/v1"
                )
                self._grok_model = settings.llm.grok_model
            else:
                self._grok_client = None
        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    async def generate(self, system_prompt: str, messages: List[Dict[str, Any]], temperature: float = 0.0, response_format: str | None = None) -> str:
        if self.provider in ["openai", "ollama", "grok"]:
            formatted_msgs = [{"role": "system", "content": system_prompt}] + messages
            kwargs = {
                "model": self.model,
                "messages": formatted_msgs,
                "temperature": temperature,
            }
            if response_format == "json":
                kwargs["response_format"] = {"type": "json_object"}

            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""
            
        elif self.provider == "anthropic":
            kwargs = {
                "model": self.model,
                "system": system_prompt,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": 4096
            }
            response = self.client.messages.create(**kwargs)
            return response.content[0].text
            
        elif self.provider == "gemini":
            # Convert generic {"role": "user/assistant", "content": ...} to Gemini parts
            contents = []
            for msg in messages:
                role = "user" if msg["role"] in ["user", "system"] else "model"
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=msg["content"])]
                    )
                )
            
            config_kwargs = {
                "system_instruction": system_prompt,
                "temperature": temperature,
            }
            if response_format == "json":
                config_kwargs["response_mime_type"] = "application/json"
                
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(**config_kwargs)
                )
                return response.text
            except Exception as e:
                # Fallback to Grok if available
                if self._grok_client:
                    print(f"Gemini failed with error: {e}. Falling back to Grok ({self._grok_model})...")
                    formatted_msgs = [{"role": "system", "content": system_prompt}] + messages
                    fallback_kwargs = {
                        "model": self._grok_model,
                        "messages": formatted_msgs,
                        "temperature": temperature,
                    }
                    if response_format == "json":
                        fallback_kwargs["response_format"] = {"type": "json_object"}
                    
                    try:
                        fallback_response = self._grok_client.chat.completions.create(**fallback_kwargs)
                        return fallback_response.choices[0].message.content or ""
                    except Exception as fallback_e:
                        print(f"Grok fallback also failed: {fallback_e}")
                        raise e # re-raise original gemini error if both fail
                else:
                    raise e
        
        return ""

    def validate_json_response(self, response_text: str) -> dict:
        try:
            # Try to parse the text directly if it is clean
            # If there's markdown formatting, strip it out.
            text = response_text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            return json.loads(text.strip())
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse LLM response as JSON: {e}\nRaw Response: {response_text}")

llm = LLMProvider()
