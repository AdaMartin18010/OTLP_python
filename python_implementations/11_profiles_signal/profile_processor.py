"""Profile Processors for batching and processing profile data."""

from typing import List, Optional
from abc import ABC, abstractmethod
import threading
import time
from queue import Queue, Empty

from .profiles_provider import ProfileData


class ProfileProcessor(ABC):
    """Abstract base class for profile processors."""
    
    @abstractmethod
    def on_emit(self, profile: ProfileData) -> None:
        """Process a profile.
        
        Args:
            profile: ProfileData to process
        """
        pass
    
    @abstractmethod
    def shutdown(self) -> None:
        """Shutdown the processor."""
        pass
    
    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Force flush any buffered profiles.
        
        Args:
            timeout_millis: Timeout in milliseconds
            
        Returns:
            bool: True if successful
        """
        return True


class BatchProfileProcessor(ProfileProcessor):
    """Batches profiles before exporting."""
    
    def __init__(
        self,
        exporter: "ProfileExporter",
        max_queue_size: int = 2048,
        schedule_delay_millis: int = 5000,
        max_export_batch_size: int = 512
    ):
        """Initialize batch processor.
        
        Args:
            exporter: Profile exporter
            max_queue_size: Maximum queue size
            schedule_delay_millis: Delay between exports
            max_export_batch_size: Maximum batch size
        """
        self.exporter = exporter
        self.max_queue_size = max_queue_size
        self.schedule_delay_millis = schedule_delay_millis
        self.max_export_batch_size = max_export_batch_size
        
        self._queue: Queue = Queue(maxsize=max_queue_size)
        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._flush_event = threading.Event()
        self._lock = threading.Lock()
        self._shutdown = False
        
        # Start worker thread
        self._start_worker()
    
    def _start_worker(self) -> None:
        """Start the worker thread."""
        self._worker_thread = threading.Thread(
            target=self._worker,
            name="ProfileBatchWorker",
            daemon=True
        )
        self._worker_thread.start()
    
    def _worker(self) -> None:
        """Worker thread for batch export."""
        while not self._stop_event.is_set():
            # Wait for schedule delay or flush event
            if self._flush_event.wait(timeout=self.schedule_delay_millis / 1000.0):
                self._flush_event.clear()
            
            # Export batch
            self._export_batch()
    
    def _export_batch(self) -> None:
        """Export a batch of profiles."""
        batch: List[ProfileData] = []
        
        # Collect profiles from queue
        while len(batch) < self.max_export_batch_size:
            try:
                profile = self._queue.get(block=False)
                batch.append(profile)
                self._queue.task_done()
            except Empty:
                break
        
        # Export batch
        if batch:
            try:
                self.exporter.export(batch)
            except Exception as e:
                # Log error but continue
                print(f"Error exporting profiles: {e}")
    
    def on_emit(self, profile: ProfileData) -> None:
        """Process a profile.
        
        Args:
            profile: ProfileData to process
        """
        if self._shutdown:
            return
        
        try:
            self._queue.put(profile, block=False)
        except Full:
            # Queue full, drop profile
            print("Profile queue full, dropping profile")
    
    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Force flush profiles.
        
        Args:
            timeout_millis: Timeout in milliseconds
            
        Returns:
            bool: True if successful
        """
        if self._shutdown:
            return False
        
        # Signal flush
        self._flush_event.set()
        
        # Wait for queue to empty
        timeout_seconds = timeout_millis / 1000.0
        deadline = time.time() + timeout_seconds
        
        while not self._queue.empty() and time.time() < deadline:
            time.sleep(0.1)
        
        return self._queue.empty()
    
    def shutdown(self) -> None:
        """Shutdown the processor."""
        with self._lock:
            if self._shutdown:
                return
            
            self._shutdown = True
        
        # Stop worker thread
        self._stop_event.set()
        self._flush_event.set()
        
        if self._worker_thread:
            self._worker_thread.join(timeout=5.0)
        
        # Final export
        self._export_batch()
        
        # Shutdown exporter
        self.exporter.shutdown()


class SimpleProfileProcessor(ProfileProcessor):
    """Exports profiles immediately without batching."""
    
    def __init__(self, exporter: "ProfileExporter"):
        """Initialize simple processor.
        
        Args:
            exporter: Profile exporter
        """
        self.exporter = exporter
        self._shutdown = False
        self._lock = threading.Lock()
    
    def on_emit(self, profile: ProfileData) -> None:
        """Process a profile.
        
        Args:
            profile: ProfileData to process
        """
        if self._shutdown:
            return
        
        try:
            self.exporter.export([profile])
        except Exception as e:
            print(f"Error exporting profile: {e}")
    
    def shutdown(self) -> None:
        """Shutdown the processor."""
        with self._lock:
            if self._shutdown:
                return
            
            self._shutdown = True
        
        self.exporter.shutdown()


from queue import Full  # Import at end to avoid circular import

