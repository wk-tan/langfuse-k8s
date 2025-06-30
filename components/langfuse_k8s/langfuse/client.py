# utils/langfuse_client.py
import atexit
import threading

from langfuse import Langfuse  # Make sure langfuse is installed: pip install langfuse

_langfuse_clients_cache = {}
_cache_lock = threading.Lock()


def get_langfuse_client(project_name: str, project_config: dict) -> Langfuse:
    """
    Gets or creates a Langfuse client instance for the given project name.
    Uses a cache for efficiency. Raises error if config is missing or init fails.
    """
    if not project_name:
        raise ValueError("No project name provided to get_langfuse_client.")

    # Check cache first (outside lock for read)
    client = _langfuse_clients_cache.get(project_name)
    if client:
        return client
    if (
        project_name in _langfuse_clients_cache
        and _langfuse_clients_cache[project_name] is None
    ):
        raise RuntimeError(
            f"Previous Langfuse client initialization failed for project '{project_name}'."
        )

    # Acquire lock to avoid race condition
    with _cache_lock:
        # Double-check cache inside lock
        client = _langfuse_clients_cache.get(project_name)
        if client:
            return client
        if (
            project_name in _langfuse_clients_cache
            and _langfuse_clients_cache[project_name] is None
        ):
            raise RuntimeError(
                f"Previous Langfuse client initialization failed for project '{project_name}'."
            )

        try:
            print(f"Instantiating Langfuse client for project: {project_name}")
            new_client = Langfuse(**project_config)
            _langfuse_clients_cache[project_name] = new_client
            return new_client
        except Exception as e:
            _langfuse_clients_cache[project_name] = None  # Mark as failed
            raise RuntimeError(
                f"Error initializing Langfuse client for '{project_name}': {e}"
            )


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
