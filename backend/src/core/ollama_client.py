"""
Ollama API Client for local LLM integration
"""

import httpx
import json
import logging
import yaml
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class OllamaClient:
    """
    Client for interacting with local Ollama service
    """
    
    def __init__(self):
        self.config = self._load_config()
        self.base_url = self.config.get('ai', {}).get('ollama', {}).get('base_url', 'http://localhost:11434')
        self.model = self.config.get('ai', {}).get('ollama', {}).get('model', 'llama3')
        self.timeout = self.config.get('ai', {}).get('ollama', {}).get('timeout', 30)
        self.temperature = self.config.get('ai', {}).get('ollama', {}).get('temperature', 0.1)

    def _load_config(self) -> Dict:
        """Load configuration from config.yaml"""
        config_path = Path(__file__).parent.parent.parent / 'config.yaml'
        if config_path.exists():
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        return {}

    async def generate_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Generate response from Ollama
        """
        url = f"{self.base_url}/api/chat"
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature
            }
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                return result.get('message', {}).get('content', "Error: No response content")
        except httpx.HTTPStatusError as e:
            error_detail = ""
            try:
                error_json = e.response.json()
                error_detail = f" - {error_json.get('error', '')}"
            except:
                error_detail = f" - {e.response.text}"
            
            logger.error(f"Ollama HTTP Error: {e.status_code}{error_detail}")
            return f"Ollama Server Error ({e.status_code}): {error_detail}. Please ensure the model '{self.model}' is fully downloaded and Ollama has enough resources."
        except Exception as e:
            logger.error(f"Ollama API Error: {str(e)}")
            return f"Ollama Connection Error: {str(e)}. Please ensure Ollama is running at {self.base_url} and '{self.model}' is installed (run 'ollama run {self.model}')."

# Singleton instance
ollama_client = OllamaClient()
