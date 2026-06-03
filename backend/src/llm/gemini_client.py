"""
Gemini API Client — Wrapper with retry logic, rate limiting, and caching.

Handles both text and vision (image) inputs while staying within free tier limits.
"""
import time
import json
import hashlib
from pathlib import Path
from typing import Optional, Union

import google.generativeai as genai
from PIL import Image

from src.utils.config import (
    GEMINI_API_KEYS,
    GEMINI_MODEL,
    GEMINI_VISION_MODEL,
    MAX_RETRIES,
    RETRY_DELAY_SECONDS,
    REQUEST_DELAY_SECONDS,
    OCR_CACHE_DIR,
)


class GeminiClient:
    """
    Wrapper around the Gemini API with:
    - Automatic rate limiting (free tier safe)
    - Retry logic with exponential backoff
    - Response caching to avoid redundant API calls
    - Both text and vision support
    - API Key Fallback Rotation for handling quotas
    """

    def __init__(self):
        if not GEMINI_API_KEYS:
            raise ValueError(
                "No API keys found. Copy .env.example to .env and add GEMINI_API_KEY."
            )
        self.api_keys = list(GEMINI_API_KEYS)
        self.current_key_idx = 0
        
        self._configure_active_key()
        
        self.last_request_time = 0.0
        self.request_count = 0
        self.total_tokens_used = 0

        # Set up cache directory
        OCR_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _configure_active_key(self):
        """Configure the Gemini library to use the currently active key."""
        active_key = self.api_keys[self.current_key_idx]
        genai.configure(api_key=active_key)
        self.model = genai.GenerativeModel(GEMINI_MODEL)
        self.vision_model = genai.GenerativeModel(GEMINI_VISION_MODEL)
        print(f"🔑 Initialized Gemini with Key {self.current_key_idx + 1}/{len(self.api_keys)}")

    def _rotate_key(self) -> bool:
        """Move to the next API key in the pool. Returns True if a new key is available."""
        if self.current_key_idx < len(self.api_keys) - 1:
            self.current_key_idx += 1
            print(f"\n🔄 Quota Exceeded! Hot-swapping to API Key {self.current_key_idx + 1}/{len(self.api_keys)}...")
            self._configure_active_key()
            return True
        return False

        # Set up cache directory
        OCR_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _rate_limit(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < REQUEST_DELAY_SECONDS:
            wait_time = REQUEST_DELAY_SECONDS - elapsed
            print(f"⏳ Rate limiting: waiting {wait_time:.1f}s...")
            time.sleep(wait_time)
        self.last_request_time = time.time()
        self.request_count += 1

    def _get_cache_key(self, prompt: str, image_path: Optional[str] = None) -> str:
        """Generate a cache key from the prompt and optional image path."""
        content = prompt
        if image_path:
            content += f"|{image_path}"
        return hashlib.md5(content.encode()).hexdigest()

    def _check_cache(self, cache_key: str) -> Optional[str]:
        """Check if we have a cached response."""
        cache_file = OCR_CACHE_DIR / f"{cache_key}.json"
        if cache_file.exists():
            with open(cache_file, "r") as f:
                data = json.load(f)
                print(f"📦 Cache hit! Saved an API call.")
                return data["response"]
        return None

    def _save_cache(self, cache_key: str, response: str, prompt: str):
        """Save a response to cache."""
        cache_file = OCR_CACHE_DIR / f"{cache_key}.json"
        with open(cache_file, "w") as f:
            json.dump(
                {
                    "prompt_preview": prompt[:200],
                    "response": response,
                    "timestamp": time.time(),
                },
                f,
                indent=2,
            )

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        use_cache: bool = True,
        temperature: float = 0.2,
    ) -> str:
        """
        Send a text prompt to Gemini and return the response.
        
        Args:
            prompt: The user prompt
            system_instruction: Optional system instruction
            use_cache: Whether to check/save cache
            temperature: Response creativity (low = more deterministic)
        
        Returns:
            The model's text response
        """
        # Check cache first
        if use_cache:
            cache_key = self._get_cache_key(prompt)
            cached = self._check_cache(cache_key)
            if cached:
                return cached

        # Rate limit
        self._rate_limit()

        # Build the model with system instruction if provided
        if system_instruction:
            model = genai.GenerativeModel(
                GEMINI_MODEL,
                system_instruction=system_instruction,
            )
        else:
            model = self.model

        # Retry loop
        for attempt in range(MAX_RETRIES):
            try:
                response = model.generate_content(
                    prompt,
                    generation_config=genai.GenerationConfig(
                        temperature=temperature,
                    ),
                )
                result = response.text

                # Cache the result
                if use_cache:
                    self._save_cache(cache_key, result, prompt)

                return result

            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "quota" in error_str.lower():
                    # Attempt to hot-swap to a fresh API key!
                    if self._rotate_key():
                        continue # If we successfully swapped, retry immediately
                        
                    wait = RETRY_DELAY_SECONDS * (attempt + 1)
                    print(f"⚠️  Rate limited (attempt {attempt+1}/{MAX_RETRIES}). Waiting {wait}s...")
                    time.sleep(wait)
                elif attempt < MAX_RETRIES - 1:
                    print(f"⚠️  API error (attempt {attempt+1}/{MAX_RETRIES}): {error_str[:100]}")
                    time.sleep(RETRY_DELAY_SECONDS)
                else:
                    raise RuntimeError(f"Gemini API failed after {MAX_RETRIES} attempts: {error_str}")

        raise RuntimeError("Gemini API failed: exhausted all retries")

    def generate_with_image(
        self,
        prompt: str,
        image_path: Union[str, Path],
        use_cache: bool = True,
        temperature: float = 0.1,
    ) -> str:
        """
        Send a prompt + image to Gemini Vision and return the response.
        Used for OCR on scanned documents.
        
        Args:
            prompt: The prompt describing what to extract
            image_path: Path to the image file
            use_cache: Whether to check/save cache
            temperature: Response creativity (low for OCR accuracy)
        
        Returns:
            The model's text response
        """
        image_path = str(image_path)

        # Check cache first
        if use_cache:
            cache_key = self._get_cache_key(prompt, image_path)
            cached = self._check_cache(cache_key)
            if cached:
                return cached

        # Rate limit
        self._rate_limit()

        # Load and optionally resize the image
        img = Image.open(image_path)
        
        # Resize if too large (saves tokens)
        from src.utils.config import OCR_IMAGE_MAX_WIDTH
        if img.width > OCR_IMAGE_MAX_WIDTH:
            ratio = OCR_IMAGE_MAX_WIDTH / img.width
            new_size = (OCR_IMAGE_MAX_WIDTH, int(img.height * ratio))
            img = img.resize(new_size, Image.LANCZOS)

        # Retry loop
        for attempt in range(MAX_RETRIES):
            try:
                response = self.vision_model.generate_content(
                    [prompt, img],
                    generation_config=genai.GenerationConfig(
                        temperature=temperature,
                    ),
                )
                result = response.text

                # Cache the result
                if use_cache:
                    self._save_cache(cache_key, result, prompt)

                return result

            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "quota" in error_str.lower():
                    # Attempt to hot-swap to a fresh API key!
                    if self._rotate_key():
                        continue # If we successfully swapped, retry immediately
                        
                    wait = RETRY_DELAY_SECONDS * (attempt + 1)
                    print(f"⚠️  Rate limited (attempt {attempt+1}/{MAX_RETRIES}). Waiting {wait}s...")
                    time.sleep(wait)
                elif attempt < MAX_RETRIES - 1:
                    print(f"⚠️  API error (attempt {attempt+1}/{MAX_RETRIES}): {error_str[:100]}")
                    time.sleep(RETRY_DELAY_SECONDS)
                else:
                    raise RuntimeError(f"Gemini Vision API failed after {MAX_RETRIES} attempts: {error_str}")

        raise RuntimeError("Gemini Vision API failed: exhausted all retries")

    def get_stats(self) -> dict:
        """Get usage statistics."""
        return {
            "total_requests": self.request_count,
            "cache_dir": str(OCR_CACHE_DIR),
        }
