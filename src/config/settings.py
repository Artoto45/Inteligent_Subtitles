from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr, BaseModel
from typing import List, Optional

class VoicemeeterConfig(BaseModel):
    enabled: bool = True
    kind: str = "banana"
    patch_on_call_profile: str = "call"
    patch_idle_profile: str = "idle"
    client_device_name_substr: str = "Voicemeeter Out B1"
    agent_device_name_substr: str = "Voicemeeter Out B2"
    
    # Nested dictionaries are a bit tricky in pure env vars without custom delimiters
    # keeping them as simple dicts/Defaults for now or flattening if needed
    strip_map: dict = {"mic_strip": 0, "vaio_strip": 3}
    bus_map: dict = {"b1_bus": 0}
    defaults: dict = {
        "mic_gain_db": 0.0,
        "vaio_gain_db": 0.0,
        "mute_mic_when_idle": True
    }

class Settings(BaseSettings):
    # App General
    mode: str = "operation"
    startup_mode: str = "warm_up"
    enable_call_predictor: bool = False
    
    # Credentials (Secrets)
    deepgram_api_key: SecretStr = Field(..., description="Deepgram API Key")
    openai_api_key: Optional[SecretStr] = Field(None, description="OpenAI API Key for semantic layer")
    
    # External Services
    deepgram_url: str = "wss://api.deepgram.com/v1/listen?model=nova-2&language=en&encoding=linear16&sentiment=true"
    vicidial_url: str = Field("https://vicidial.example.com", description="VICIdial Server URL")
    
    # UI
    monitor_region: List[int] = [0, 0, 1920, 1080]
    
    # Submodules
    voicemeeter: VoicemeeterConfig = VoicemeeterConfig()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Ignore extra fields in .env
    )

# Global settings instance
try:
    settings = Settings()
except Exception as e:
    # Fallback initialization to allow app to start even if .env is missing (for first run or tests)
    # But warnings should be logged
    print(f"Warning: Could not load settings from .env: {e}")
    # Creating a dummy instance for intellisense/mocking purposes if needed, 
    # but practically we want it to fail or use defaults if sufficient.
    # For now, let's let it crash or handle it where imported.
    raise e
