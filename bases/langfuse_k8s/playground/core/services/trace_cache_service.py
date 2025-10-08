"""
Trace Cache Service for Dataset Generator.

Provides caching of bulk trace fetches to reduce redundant API calls
during dataset generation workflow.
"""

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional


class TraceCacheService:
    """Service for caching bulk trace data."""

    def __init__(self, cache_dir: str = ".nicegui/trace_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_expiry_hours = 1  # Cache expires after 1 hour

    def _get_cache_key(
        self, project_name: str, dataset_name: str, run_names: List[str]
    ) -> str:
        """Generate cache key for the request."""
        key_data = {
            "project": project_name,
            "dataset": dataset_name,
            "run_names": sorted(run_names),  # Sort for consistent keys
        }
        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_string.encode()).hexdigest()

    def _get_cache_file_path(self, cache_key: str, user_id: str = "default") -> Path:
        """Get cache file path for user with timestamp in filename."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        return self.cache_dir / f"traces_{user_id}_{timestamp}_{cache_key}.json"

    def _find_valid_cache_file(
        self, cache_key: str, user_id: str = "default"
    ) -> Optional[Path]:
        """Find valid cache file by checking filenames (no file I/O needed)."""
        pattern = f"traces_{user_id}_*_{cache_key}.json"
        current_time = datetime.now()

        for cache_file in self.cache_dir.glob(pattern):
            try:
                # Extract timestamp from filename: traces_user_YYYYMMDD_HHMM_hash.json
                parts = cache_file.stem.split("_")
                if len(parts) >= 4:
                    timestamp_str = f"{parts[2]}_{parts[3]}"  # YYYYMMDD_HHMM
                    file_time = datetime.strptime(timestamp_str, "%Y%m%d_%H%M")
                    expiry_time = file_time + timedelta(hours=self.cache_expiry_hours)

                    if current_time < expiry_time:
                        return cache_file
                    else:
                        # Auto-cleanup expired files
                        print(f"🗑️ Removing expired cache: {cache_file.name}")
                        cache_file.unlink()
            except Exception as e:
                print(f"Error processing cache file {cache_file}: {e}")
                # Remove malformed cache files
                try:
                    cache_file.unlink()
                except Exception:
                    pass

        return None

    def _is_cache_valid(self, cache_file: Path) -> bool:
        """Check if cache file is still valid (not expired)."""
        if not cache_file.exists():
            return False

        try:
            with open(cache_file, "r") as f:
                cache_data = json.load(f)

            cached_time = datetime.fromisoformat(cache_data.get("timestamp", ""))
            expiry_time = cached_time + timedelta(hours=self.cache_expiry_hours)

            return datetime.now() < expiry_time
        except Exception:
            return False

    def get_cached_traces(
        self,
        project_name: str,
        dataset_name: str,
        run_names: List[str],
        user_id: str = "default",
    ) -> Optional[Dict[str, List]]:
        """Get cached traces if available and valid (filename-based validation)."""
        cache_key = self._get_cache_key(project_name, dataset_name, run_names)

        # Find valid cache file by filename only (no file I/O for validation!)
        cache_file = self._find_valid_cache_file(cache_key, user_id)

        if cache_file is None:
            return None

        try:
            # Only read file if we know it's valid from filename
            with open(cache_file, "r") as f:
                cache_data = json.load(f)

            print(
                f"📋 Using cached trace data for {len(run_names)} runs from {cache_file.name}"
            )
            return cache_data.get("traces_by_run", {})

        except Exception as e:
            print(f"Error reading cache file: {e}")
            # Remove corrupted cache file
            try:
                cache_file.unlink()
            except Exception:
                pass
            return None

    def cache_traces(
        self,
        project_name: str,
        dataset_name: str,
        run_names: List[str],
        traces_by_run: Dict[str, List],
        user_id: str = "default",
    ):
        """Cache traces data for future use with timestamp in filename."""
        cache_key = self._get_cache_key(project_name, dataset_name, run_names)
        cache_file = self._get_cache_file_path(cache_key, user_id)

        try:
            # Convert trace objects to serializable format (include output for cross-join)
            serializable_traces = {}
            for run_name, traces in traces_by_run.items():
                serializable_traces[run_name] = []
                for trace in traces:
                    # Store trace info including output and metadata for cross-join generation
                    trace_data = {
                        "id": getattr(trace, "id", ""),
                        "tags": getattr(trace, "tags", []),
                        "output": getattr(trace, "output", None),  # Cache output too!
                        "metadata": getattr(
                            trace, "metadata", {}
                        ),  # Cache metadata including dataset_item_id!
                    }
                    serializable_traces[run_name].append(trace_data)

            cache_data = {
                "timestamp": datetime.now().isoformat(),
                "project_name": project_name,
                "dataset_name": dataset_name,
                "run_names": run_names,
                "traces_by_run": serializable_traces,
            }

            with open(cache_file, "w") as f:
                json.dump(cache_data, f, indent=2)

            print(
                f"💾 Cached trace data for {len(run_names)} runs to {cache_file.name}"
            )

        except Exception as e:
            print(f"Error caching traces: {e}")

    def cleanup_expired_cache(self, user_id: str = "default"):
        """Remove expired cache files for user."""
        pattern = f"traces_{user_id}_*.json"
        for cache_file in self.cache_dir.glob(pattern):
            if not self._is_cache_valid(cache_file):
                try:
                    cache_file.unlink()
                    print(f"🗑️ Cleaned up expired cache: {cache_file.name}")
                except Exception as e:
                    print(f"Error cleaning cache file {cache_file}: {e}")


# Global instance
trace_cache_service = TraceCacheService()
