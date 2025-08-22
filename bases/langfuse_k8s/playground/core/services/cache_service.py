"""
Cache Service for Pulsifi Prompt Lab.
Manages document caches with Google Vertex AI and GCS integration.
"""

import threading

import html2text
from google import genai
from google.genai import types
from langfuse_k8s.gcp.cloud_storage.core import GCSClient
from langfuse_k8s.playground.config.settings import cache_settings

INSTRUCTION = (
    "Your task is to carefully read and understand the psychology documents provided. "
    "You should accurately answer users' questions based solely on the information in these documents without adding extra knowledge. "
    "Provide concise, clear, and contextually relevant responses while maintaining professionalism. "
    "If the question cannot be answered based on the information in the documents, clearly state that the answer is not available in the provided content."
)


class CacheService:
    """Service for managing document caches with Google Vertex AI."""

    def __init__(self):
        self.settings = cache_settings
        self.storage_client = GCSClient(bucket_name=cache_settings.BUCKET_NAME)
        self.cag_client = genai.Client(vertexai=True, location="us-central1")

    def _html_2_markdown(self, html_text: str) -> str:
        ht = html2text.HTML2Text()
        return ht.handle(html_text)

    def _load_data(self, file_names: list[str]) -> str:
        """Load and convert HTML files from GCS for a specific key (e.g., topic folder)."""
        combined_markdown = ""
        for file_name in file_names:
            print(f"Processing {file_name}...")
            text = self.storage_client.read_file_from_gcs(file_name)
            if file_name.endswith(".html"):
                markdown_content = self._html_2_markdown(text)
            else:
                markdown_content = text
            if markdown_content:
                combined_markdown += (
                    f"## Source: {file_name}\n\n{markdown_content}\n\n\n"
                )
        return combined_markdown

    def get_cache(self, name: str):
        try:
            cache = self.cag_client.caches.get(name=name)
        except Exception:
            cache = None

        return cache

    def validate_cache(self, cache_key: str) -> tuple[bool, str, dict]:
        """
        Validate if a cache exists and is not expired.

        Returns:
            tuple: (is_valid, status_message, cache_info)
        """
        if not cache_key:
            return False, "No cache selected", {}

        try:
            cache = self.cag_client.caches.get(name=cache_key)
            if not cache:
                return False, "Cache not found", {}

            # Cache is valid
            return (
                True,
                f"Cache '{cache.display_name}' is valid until {cache.expire_time.isoformat()}",  # pyright: ignore
                {
                    "cache_key": cache_key,
                    "display_name": cache.display_name,
                    "expires_at": cache.expire_time.isoformat(),  # pyright: ignore
                    "created_at": cache.create_time.isoformat(),  # pyright: ignore
                },
            )

        except Exception as e:
            error_msg = str(e)
            if "404" in error_msg or "NOTFOUND" in error_msg:
                return (
                    False,
                    f"Cache '{cache_key}' no longer exists (may have been deleted)",
                    {},
                )
            else:
                return False, f"Error validating cache: {error_msg}", {}

    def get_cache_list(self) -> list[dict]:
        """Get all cache entries with their info."""
        caches = {
            c.name: {
                "metadata": {"document": c.display_name, "model": c.model},
                "datetime": {"created_at": c.create_time, "expire_at": c.expire_time},
            }
            for c in self.cag_client.caches.list()
        }
        cache_list = []
        for cache_key, cache_info in caches.items():
            cache_list.append(
                {
                    "key": cache_key,
                    "metadata": cache_info["metadata"],
                    "datetime": cache_info["datetime"],
                }
            )
        return cache_list

    def get_cache_options_for_dropdown(self) -> dict[str, str]:
        """Get cache options formatted for UI dropdown (cache_key -> display_name)."""
        try:
            caches = self.cag_client.caches.list()
            cache_options = {}

            for cache in caches:
                # Format: "Document Title - Cache Key (short)" with status
                cache_key = cache.name
                display_name = cache.display_name
                # Get shorter cache key for display (last part after last slash)
                short_key = cache_key.split("/")[-1] if "/" in cache_key else cache_key  # pyright: ignore
                display_label = f"{display_name} - {short_key}"

                cache_options[cache_key] = display_label
            return cache_options
        except Exception as e:
            print(f"Error getting cache options: {e}")
            return {}

    def create_cache(self, document_name: str, model_name: str) -> str:
        """Create cache from document - key auto-generated by Google SDK"""
        try:
            # Load document content
            combined_markdown = self._load_data([document_name])

            google_cache = self.cag_client.caches.create(
                model=model_name,
                config=types.CreateCachedContentConfig(
                    display_name=document_name,
                    system_instruction=INSTRUCTION,
                    contents=[combined_markdown],
                    ttl=f"{cache_settings.TTL}s",
                ),
            )
            return f"✅ Successfully created cache '{document_name}' with key: {google_cache.name}"

        except Exception as e:
            return f"❌ Error creating cache: {str(e)}"

    def delete_cache(self, cache_key: str) -> str:
        """Delete cache entry by key."""
        try:
            self.cag_client.caches.delete(name=cache_key)

            return f"✅ Successfully deleted cache '{cache_key}'"

        except Exception as e:
            return f"❌ Error deleting cache: {str(e)}"


# --- Global Singleton Logic ---

_cache_service_instance: CacheService | None = None
_cache_service_lock = threading.Lock()


def get_cache_service() -> CacheService:
    """Get or create the global cache service instance."""
    global _cache_service_instance
    with _cache_service_lock:
        if _cache_service_instance is None:
            _cache_service_instance = CacheService()
        return _cache_service_instance


# Global cache service instance
cache_service = get_cache_service()
