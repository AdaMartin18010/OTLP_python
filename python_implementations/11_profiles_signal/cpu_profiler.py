"""CPU Profiler implementation.

Provides CPU profiling capabilities using Python's cProfile.
"""

import cProfile
import pstats
import io
from typing import Dict, List, Any
from datetime import datetime
import time

from .profiles_provider import Profiler, ProfileData


class CPUProfiler(Profiler):
    """CPU profiler using cProfile."""
    
    def __init__(self, name: str, provider: "ProfilesProvider"):
        """Initialize CPU profiler.
        
        Args:
            name: Profiler name
            provider: Parent ProfilesProvider
        """
        super().__init__(name, provider)
        self._profiler: cProfile.Profile = None
        self._start_time: float = 0
    
    def start(self) -> None:
        """Start CPU profiling."""
        if self._active:
            raise RuntimeError("Profiler already active")
        
        self._profiler = cProfile.Profile()
        self._start_time = time.time()
        self._profiler.enable()
        self._active = True
    
    def stop(self) -> ProfileData:
        """Stop CPU profiling and return data.
        
        Returns:
            ProfileData: Collected profile data
        """
        if not self._active:
            raise RuntimeError("Profiler not active")
        
        self._profiler.disable()
        self._active = False
        
        duration_nanos = int((time.time() - self._start_time) * 1e9)
        
        # Extract statistics
        stats = pstats.Stats(self._profiler)
        stats.sort_stats('cumulative')
        
        # Convert to samples format
        samples = self._extract_samples(stats)
        
        return ProfileData(
            timestamp=datetime.utcnow(),
            profile_type="cpu",
            duration_nanos=duration_nanos,
            samples=samples,
            attributes={
                "profiler.name": self.name,
                "profiler.type": "cpu",
                "profiler.implementation": "cProfile"
            },
            resource=self.provider.resource
        )
    
    def _extract_samples(self, stats: pstats.Stats) -> List[Dict[str, Any]]:
        """Extract samples from pstats.
        
        Args:
            stats: Statistics from cProfile
            
        Returns:
            List of sample dictionaries
        """
        samples = []
        
        # Get statistics as string
        stream = io.StringIO()
        stats.stream = stream
        stats.print_stats(50)  # Top 50 functions
        stats_str = stream.getvalue()
        
        # Parse statistics
        for line in stats_str.split('\n'):
            if line.strip() and not line.startswith(('   ', 'Ordered')):
                parts = line.split()
                if len(parts) >= 6:
                    try:
                        sample = {
                            "ncalls": parts[0],
                            "tottime": float(parts[1]),
                            "percall": float(parts[2]),
                            "cumtime": float(parts[3]),
                            "percall_cum": float(parts[4]),
                            "function": ' '.join(parts[5:])
                        }
                        samples.append(sample)
                    except (ValueError, IndexError):
                        continue
        
        return samples
    
    def get_stats_string(self) -> str:
        """Get statistics as formatted string.
        
        Returns:
            str: Formatted statistics
        """
        if not self._profiler:
            return "No profiling data available"
        
        stream = io.StringIO()
        stats = pstats.Stats(self._profiler, stream=stream)
        stats.sort_stats('cumulative')
        stats.print_stats(50)
        
        return stream.getvalue()


class SamplingCPUProfiler(Profiler):
    """Sampling CPU profiler for lower overhead.
    
    Note: This is a placeholder for py-spy integration.
    """
    
    def __init__(self, name: str, provider: "ProfilesProvider", interval: float = 0.01):
        """Initialize sampling profiler.
        
        Args:
            name: Profiler name
            provider: Parent ProfilesProvider
            interval: Sampling interval in seconds
        """
        super().__init__(name, provider)
        self.interval = interval
        self._samples: List[Dict[str, Any]] = []
        self._start_time: float = 0
    
    def start(self) -> None:
        """Start sampling profiling."""
        if self._active:
            raise RuntimeError("Profiler already active")
        
        self._samples = []
        self._start_time = time.time()
        self._active = True
        
        # Note: Full implementation would use py-spy or similar
        # This is a simplified version for demonstration
    
    def stop(self) -> ProfileData:
        """Stop sampling profiling and return data.
        
        Returns:
            ProfileData: Collected profile data
        """
        if not self._active:
            raise RuntimeError("Profiler not active")
        
        self._active = False
        duration_nanos = int((time.time() - self._start_time) * 1e9)
        
        return ProfileData(
            timestamp=datetime.utcnow(),
            profile_type="cpu_sampling",
            duration_nanos=duration_nanos,
            samples=self._samples,
            attributes={
                "profiler.name": self.name,
                "profiler.type": "cpu_sampling",
                "profiler.interval": self.interval
            },
            resource=self.provider.resource
        )

