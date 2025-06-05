# utils/langfuse_client.py
import atexit
import threading
from typing import Optional

from langfuse import Langfuse  # Make sure langfuse is installed: pip install langfuse

_langfuse_clients_cache = {}
_cache_lock = threading.Lock()


def get_langfuse_client(project_name: str, project_config: dict) -> Optional[Langfuse]:
    """
    Gets or creates a Langfuse client instance for the given project name.
    Uses a cache for efficiency. Returns None if config is missing or init fails.
    """
    if not project_name:
        print("Error: No project name provided to get_langfuse_client.")
        return None

    # Check cache first (outside lock for read)
    client = _langfuse_clients_cache.get(project_name)
    if client:
        return client
    # Check if initialization previously failed for this project
    if (
        project_name in _langfuse_clients_cache
        and _langfuse_clients_cache[project_name] is None
    ):
        # print(f"Langfuse client initialization previously failed for {project_name}.")
        return (
            None  # Don't retry failed initializations repeatedly without reload/restart
        )

    # If not cached or previously failed, acquire lock to potentially create
    with _cache_lock:
        # Double-check cache inside lock (another thread might have created it)
        client = _langfuse_clients_cache.get(project_name)
        if client:
            return client
        # Also re-check failed state inside lock
        if (
            project_name in _langfuse_clients_cache
            and _langfuse_clients_cache[project_name] is None
        ):
            return None

        try:
            print(f"Instantiating Langfuse client for project: {project_name}")
            new_client = Langfuse(**project_config)
            _langfuse_clients_cache[project_name] = new_client
            return new_client
        except Exception as e:
            print(f"Error initializing Langfuse client for {project_name}: {e}")
            _langfuse_clients_cache[project_name] = None  # Mark as failed
            return None


def shutdown_all_langfuse_clients():
    """Shuts down all cached Langfuse clients gracefully."""
    print("Attempting to shutdown all Langfuse clients...")
    # Create a copy of items to avoid issues if cache is modified during iteration (though lock helps)
    with _cache_lock:
        clients_to_shutdown = list(_langfuse_clients_cache.items())

    for project, client in clients_to_shutdown:
        if client:
            try:
                print(f"Shutting down client for project {project}...")
                client.shutdown()  # shutdown() is generally preferred over flush() on exit
                print(f"Client for {project} shut down successfully.")
            except Exception as e:
                print(f"Error shutting down Langfuse client for {project}: {e}")
        _langfuse_clients_cache[project] = (
            None  # Clear from cache after shutdown attempt
        )


# Register the shutdown hook
atexit.register(shutdown_all_langfuse_clients)
