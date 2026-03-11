import os
from pathlib import Path
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()

class LLMSettings(BaseModel):
    provider: str = Field(default=os.getenv("DEFAULT_LLM_PROVIDER", "openai"))
    openai_api_key: str | None = Field(default=os.getenv("OPENAI_API_KEY"))
    anthropic_api_key: str | None = Field(default=os.getenv("ANTHROPIC_API_KEY"))
    gemini_api_key: str | None = Field(default=os.getenv("GEMINI_API_KEY"))
    grok_api_key: str | None = Field(default=os.getenv("GROK_API_KEY"))
    ollama_base_url: str = Field(default=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    
    # Models
    openai_model: str = Field(default=os.getenv("OPENAI_MODEL", "gpt-4o"))
    anthropic_model: str = Field(default=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"))
    gemini_model: str = Field(default=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    grok_model: str = Field(default=os.getenv("GROK_MODEL", "grok-beta"))
    ollama_model: str = Field(default=os.getenv("OLLAMA_MODEL", "llama3.1"))


class AgentSettings(BaseModel):
    max_steps: int = Field(default=int(os.getenv("MAX_STEPS", "50")))
    timeout_seconds: int = Field(default=int(os.getenv("TIMEOUT_SECONDS", "30")))
    headless: bool = Field(default=os.getenv("HEADLESS", "false").lower() == "true")
    logs_dir: str = Field(default=os.getenv("LOGS_DIR", "logs"))


class Config(BaseModel):
    llm: LLMSettings = LLMSettings()
    agent: AgentSettings = AgentSettings()
    base_dir: Path = Path(__file__).parent.parent.parent

settings = Config()
