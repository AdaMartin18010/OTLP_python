"""Memory Profiler implementation.

Provides memory profiling capabilities using tracemalloc.
"""

import tracemalloc
from typing import Dict, List, Any, Optional
from datetime import datetime
import time

from .profiles_provider import Profiler, ProfileData


class MemoryProfiler(Profiler):
    """Memory profiler using tracemalloc."""
    
    def __init__(self, name: str, provider: "ProfilesProvider", max_frames: int = 10):
        """Initialize memory profiler.
        
        Args:
            name: Profiler name
            provider: Parent ProfilesProvider
            max_frames: Maximum number of frames to capture
        """
        super().__init__(name, provider)
        self.max_frames = max_frames
        self._start_snapshot: Optional[tracemalloc.Snapshot] = None
        self._start_time: float = 0
    
    def start(self) -> None:
        """Start memory profiling."""
        if self._active:
            raise RuntimeError("Profiler already active")
        
        if not tracemalloc.is_tracing():
            tracemalloc.start(self.max_frames)
        
        self._start_snapshot = tracemalloc.take_snapshot()
        self._start_time = time.time()
        self._active = True
    
    def stop(self) -> ProfileData:
        """Stop memory profiling and return data.
        
        Returns:
            ProfileData: Collected profile data
        """
        if not self._active:
            raise RuntimeError("Profiler not active")
        
        end_snapshot = tracemalloc.take_snapshot()
        self._active = False
        
        duration_nanos = int((time.time() - self._start_time) * 1e9)
        
        # Compare snapshots
        top_stats = end_snapshot.compare_to(self._start_snapshot, 'lineno')
        
        # Extract samples
        samples = self._extract_samples(top_stats)
        
        # Get current memory usage
        current, peak = tracemalloc.get_traced_memory()
        
        return ProfileData(
            timestamp=datetime.utcnow(),
            profile_type="memory",
            duration_nanos=duration_nanos,
            samples=samples,
            attributes={
                "profiler.name": self.name,
                "profiler.type": "memory",
                "profiler.implementation": "tracemalloc",
                "memory.current_bytes": current,
                "memory.peak_bytes": peak
            },
            resource=self.provider.resource
        )
    
    def _extract_samples(
        self,
        top_stats: List[tracemalloc.StatisticDiff]
    ) -> List[Dict[str, Any]]:
        """Extract samples from tracemalloc statistics.
        
        Args:
            top_stats: Statistics from tracemalloc
            
        Returns:
            List of sample dictionaries
        """
        samples = []
        
        for stat in top_stats[:50]:  # Top 50 allocations
            sample = {
                "filename": stat.traceback.format()[0] if stat.traceback else "unknown",
                "size_bytes": stat.size,
                "size_diff_bytes": stat.size_diff,
                "count": stat.count,
                "count_diff": stat.count_diff
            }
            
            # Add traceback if available
            if stat.traceback:
                sample["traceback"] = stat.traceback.format()
            
            samples.append(sample)
        
        return samples
    
    def get_current_memory(self) -> Dict[str, int]:
        """Get current memory usage.
        
        Returns:
            Dict with current and peak memory usage
        """
        if tracemalloc.is_tracing():
            current, peak = tracemalloc.get_traced_memory()
            return {
                "current_bytes": current,
                "peak_bytes": peak
            }
        return {
            "current_bytes": 0,
            "peak_bytes": 0
        }


class ObjectTracker:
    """Track object allocations and deallocations."""
    
    def __init__(self):
        """Initialize object tracker."""
        self._tracked_objects: Dict[int, Any] = {}
        self._allocation_counts: Dict[str, int] = {}
    
    def track(self, obj: Any) -> None:
        """Track an object.
        
        Args:
            obj: Object to track
        """
        obj_id = id(obj)
        obj_type = type(obj).__name__
        
        self._tracked_objects[obj_id] = obj
        self._allocation_counts[obj_type] = self._allocation_counts.get(obj_type, 0) + 1
    
    def untrack(self, obj: Any) -> None:
        """Untrack an object.
        
        Args:
            obj: Object to untrack
        """
        obj_id = id(obj)
        if obj_id in self._tracked_objects:
            del self._tracked_objects[obj_id]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get tracking statistics.
        
        Returns:
            Dict with statistics
        """
        return {
            "total_tracked": len(self._tracked_objects),
            "allocations_by_type": dict(self._allocation_counts),
            "tracked_types": list(set(type(obj).__name__ for obj in self._tracked_objects.values()))
        }
    
    def clear(self) -> None:
        """Clear all tracked objects."""
        self._tracked_objects.clear()
        self._allocation_counts.clear()

