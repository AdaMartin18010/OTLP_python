"""Profiles Provider implementation.

Provides the main API for continuous profiling in OpenTelemetry.
"""

from typing import Optional, Dict, List, Any
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import threading
import time


@dataclass
class ProfileData:
    """Represents a single profile sample."""
    
    timestamp: datetime
    profile_type: str  # "cpu", "memory", "goroutine", etc.
    duration_nanos: int
    samples: List[Dict[str, Any]]
    attributes: Dict[str, Any] = field(default_factory=dict)
    resource: Dict[str, Any] = field(default_factory=dict)


class Profiler(ABC):
    """Abstract base class for profilers."""
    
    def __init__(self, name: str, provider: "ProfilesProvider"):
        """Initialize profiler.
        
        Args:
            name: Profiler name
            provider: Parent ProfilesProvider
        """
        self.name = name
        self.provider = provider
        self._active = False
    
    @abstractmethod
    def start(self) -> None:
        """Start profiling."""
        pass
    
    @abstractmethod
    def stop(self) -> ProfileData:
        """Stop profiling and return data.
        
        Returns:
            ProfileData: Collected profile data
        """
        pass
    
    def profile_context(self):
        """Context manager for profiling.
        
        Example:
            with profiler.profile_context():
                # code to profile
                pass
        """
        return ProfileContext(self)
    
    @property
    def active(self) -> bool:
        """Check if profiler is active."""
        return self._active


class ProfileContext:
    """Context manager for profiling."""
    
    def __init__(self, profiler: Profiler):
        """Initialize context.
        
        Args:
            profiler: Profiler instance
        """
        self.profiler = profiler
        self.profile_data: Optional[ProfileData] = None
    
    def __enter__(self):
        """Enter context."""
        self.profiler.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context."""
        self.profile_data = self.profiler.stop()
        return False


class ProfilesProvider:
    """Profiles Provider for managing profilers."""
    
    def __init__(
        self,
        resource: Optional[Dict[str, Any]] = None,
        processors: Optional[List[Any]] = None
    ):
        """Initialize ProfilesProvider.
        
        Args:
            resource: Resource attributes
            processors: Profile processors
        """
        self.resource = resource or {}
        self.processors = processors or []
        self._profilers: Dict[str, Profiler] = {}
        self._lock = threading.Lock()
        self._shutdown = False
    
    def get_profiler(
        self,
        name: str,
        version: Optional[str] = None,
        schema_url: Optional[str] = None
    ) -> Profiler:
        """Get or create a profiler.
        
        Args:
            name: Profiler name
            version: Profiler version
            schema_url: Schema URL
            
        Returns:
            Profiler: Profiler instance
        """
        key = f"{name}@{version}" if version else name
        
        with self._lock:
            if key not in self._profilers:
                # Create default CPU profiler
                from .cpu_profiler import CPUProfiler
                self._profilers[key] = CPUProfiler(name, self)
            
            return self._profilers[key]
    
    def add_profile_processor(self, processor: Any) -> None:
        """Add a profile processor.
        
        Args:
            processor: Profile processor to add
        """
        with self._lock:
            if not self._shutdown:
                self.processors.append(processor)
    
    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Force flush all processors.
        
        Args:
            timeout_millis: Timeout in milliseconds
            
        Returns:
            bool: True if successful
        """
        success = True
        for processor in self.processors:
            if hasattr(processor, 'force_flush'):
                if not processor.force_flush(timeout_millis):
                    success = False
        return success
    
    def shutdown(self) -> None:
        """Shutdown the provider."""
        with self._lock:
            if self._shutdown:
                return
            
            self._shutdown = True
            
            # Stop all active profilers
            for profiler in self._profilers.values():
                if profiler.active:
                    profiler.stop()
            
            # Shutdown processors
            for processor in self.processors:
                if hasattr(processor, 'shutdown'):
                    processor.shutdown()


# Global provider instance
_PROFILES_PROVIDER: Optional[ProfilesProvider] = None
_PROVIDER_LOCK = threading.Lock()


def get_profiles_provider() -> ProfilesProvider:
    """Get the global profiles provider.
    
    Returns:
        ProfilesProvider: Global provider instance
    """
    global _PROFILES_PROVIDER
    
    if _PROFILES_PROVIDER is None:
        with _PROVIDER_LOCK:
            if _PROFILES_PROVIDER is None:
                _PROFILES_PROVIDER = ProfilesProvider()
    
    return _PROFILES_PROVIDER


def set_profiles_provider(provider: ProfilesProvider) -> None:
    """Set the global profiles provider.
    
    Args:
        provider: Provider instance to set
    """
    global _PROFILES_PROVIDER
    
    with _PROVIDER_LOCK:
        _PROFILES_PROVIDER = provider


def get_profiler(
    name: str,
    version: Optional[str] = None,
    schema_url: Optional[str] = None
) -> Profiler:
    """Get a profiler from the global provider.
    
    Args:
        name: Profiler name
        version: Profiler version
        schema_url: Schema URL
        
    Returns:
        Profiler: Profiler instance
    """
    return get_profiles_provider().get_profiler(name, version, schema_url)

