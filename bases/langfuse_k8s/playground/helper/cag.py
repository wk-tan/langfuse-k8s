# utils/psychology_cache_manager.py

import threading

import html2text
from langfuse_k8s.gcp.cloud_storage.core import GCSClient
from langfuse_k8s.settings.core import CAGSettings

cag_settings = CAGSettings()  # pyright: ignore


class PsychologyCacheManager:
    def __init__(self, settings: CAGSettings):
        self.settings = settings
        self.storage_client = GCSClient(bucket_name=settings.BUCKET_NAME)

        self._cache_store = {}  # key -> cache object
        self._lock = threading.Lock()

    def _html_2_markdown(self, html_text: str) -> str:
        ht = html2text.HTML2Text()
        return ht.handle(html_text)

    def _load_data(self, file_names: list[str]) -> str:
        """Load and convert HTML files from GCS for a specific key (e.g., topic folder)."""
        combined_markdown = ""
        for file_name in file_names:
            print(f"Processing {file_name}...")
            html_text = self.storage_client.read_file_from_gcs(file_name)
            markdown_content = self._html_2_markdown(html_text)
            if markdown_content:
                combined_markdown += (
                    f"## Source: {file_name}\n\n{markdown_content}\n\n\n"
                )
        return combined_markdown

    def get_cache_name(self, key: tuple[str, str]):
        """Get cache name for the key."""
        with self._lock:
            return self._cache_store.get(key)

    def create_cache(self, key: tuple[str, str], combined_markdown):
        """Create cache from documents"""
        # TODO: cag_client.create_cache
        cache_name = "create cache, get the cache name"
        with self._lock:
            self._cache_store[key] = cache_name

    def delete_cache(self, key: tuple[str, str]):
        """Delete cache entry by key."""
        with self._lock:
            cache_name = self._cache_store.get(key)
            # cag_client.caches.delete(name=cache_name)
            self._cache_store.pop(key, None)


# --- Global Singleton Logic ---

_cache_manager_instance: PsychologyCacheManager | None = None
_cache_manager_lock = threading.Lock()


def get_psychology_cache_manager(settings: CAGSettings) -> PsychologyCacheManager:
    global _cache_manager_instance
    with _cache_manager_lock:
        if _cache_manager_instance is None:
            _cache_manager_instance = PsychologyCacheManager(settings)
        return _cache_manager_instance


cache_manager = get_psychology_cache_manager(cag_settings)
