"""Exponential Histogram implementation for OpenTelemetry.

Provides efficient histogram with exponentially-sized buckets.
"""

import math
from typing import Dict, List, Optional
from dataclasses import dataclass, field
import threading


@dataclass
class ExponentialBucket:
    """Represents a single bucket in exponential histogram."""
    
    offset: int
    counts: List[int] = field(default_factory=list)
    
    def increment(self, index: int) -> None:
        """Increment count at index.
        
        Args:
            index: Bucket index
        """
        # Extend counts list if needed
        while len(self.counts) <= index:
            self.counts.append(0)
        
        self.counts[index] += 1
    
    def get_count(self, index: int) -> int:
        """Get count at index.
        
        Args:
            index: Bucket index
            
        Returns:
            int: Count at index
        """
        if 0 <= index < len(self.counts):
            return self.counts[index]
        return 0


class ExponentialHistogram:
    """Exponential histogram for efficient quantile calculation.
    
    Uses exponentially-sized buckets to provide high accuracy
    with low memory overhead.
    """
    
    def __init__(
        self,
        name: str,
        description: str = "",
        unit: str = "",
        max_scale: int = 20,
        max_size: int = 160
    ):
        """Initialize exponential histogram.
        
        Args:
            name: Histogram name
            description: Histogram description
            unit: Measurement unit
            max_scale: Maximum scale (precision level)
            max_size: Maximum number of buckets
        """
        self.name = name
        self.description = description
        self.unit = unit
        self.max_scale = max_scale
        self.max_size = max_size
        
        # Current state
        self._scale = max_scale
        self._zero_count = 0
        self._positive = ExponentialBucket(offset=0)
        self._negative = ExponentialBucket(offset=0)
        self._sum = 0.0
        self._count = 0
        self._min: Optional[float] = None
        self._max: Optional[float] = None
        
        # Thread safety
        self._lock = threading.Lock()
    
    def record(self, value: float, attributes: Optional[Dict[str, any]] = None) -> None:
        """Record a value in the histogram.
        
        Args:
            value: Value to record
            attributes: Optional attributes
        """
        with self._lock:
            self._count += 1
            self._sum += value
            
            # Update min/max
            if self._min is None or value < self._min:
                self._min = value
            if self._max is None or value > self._max:
                self._max = value
            
            # Handle zero
            if value == 0:
                self._zero_count += 1
                return
            
            # Determine bucket
            if value > 0:
                self._record_positive(value)
            else:
                self._record_negative(abs(value))
    
    def _record_positive(self, value: float) -> None:
        """Record positive value.
        
        Args:
            value: Positive value
        """
        index = self._get_bucket_index(value)
        self._positive.increment(index)
        
        # Check if we need to downscale
        if len(self._positive.counts) > self.max_size:
            self._downscale()
    
    def _record_negative(self, value: float) -> None:
        """Record negative value.
        
        Args:
            value: Absolute value of negative number
        """
        index = self._get_bucket_index(value)
        self._negative.increment(index)
        
        # Check if we need to downscale
        if len(self._negative.counts) > self.max_size:
            self._downscale()
    
    def _get_bucket_index(self, value: float) -> int:
        """Get bucket index for value.
        
        Args:
            value: Value to bucket
            
        Returns:
            int: Bucket index
        """
        # Calculate index based on scale
        # index = floor(log2(value) * 2^scale)
        log_value = math.log2(value)
        scale_factor = 2 ** self._scale
        index = int(math.floor(log_value * scale_factor))
        
        return max(0, index)
    
    def _downscale(self) -> None:
        """Reduce scale to fit within max_size."""
        if self._scale <= 0:
            return
        
        self._scale -= 1
        
        # Merge buckets
        self._positive = self._merge_buckets(self._positive)
        self._negative = self._merge_buckets(self._negative)
    
    def _merge_buckets(self, bucket: ExponentialBucket) -> ExponentialBucket:
        """Merge adjacent buckets.
        
        Args:
            bucket: Bucket to merge
            
        Returns:
            ExponentialBucket: Merged bucket
        """
        new_counts = []
        
        # Merge pairs of buckets
        for i in range(0, len(bucket.counts), 2):
            count = bucket.counts[i]
            if i + 1 < len(bucket.counts):
                count += bucket.counts[i + 1]
            new_counts.append(count)
        
        return ExponentialBucket(
            offset=bucket.offset // 2,
            counts=new_counts
        )
    
    def get_percentile(self, p: float) -> float:
        """Calculate percentile.
        
        Args:
            p: Percentile (0-100)
            
        Returns:
            float: Value at percentile
        """
        if self._count == 0:
            return 0.0
        
        target_count = int(self._count * (p / 100.0))
        
        # Count through buckets
        cumulative = 0
        
        # Check zero bucket
        cumulative += self._zero_count
        if cumulative >= target_count:
            return 0.0
        
        # Check negative buckets
        for i, count in enumerate(self._negative.counts):
            cumulative += count
            if cumulative >= target_count:
                return -self._get_bucket_value(i)
        
        # Check positive buckets
        for i, count in enumerate(self._positive.counts):
            cumulative += count
            if cumulative >= target_count:
                return self._get_bucket_value(i)
        
        return self._max if self._max else 0.0
    
    def _get_bucket_value(self, index: int) -> float:
        """Get representative value for bucket.
        
        Args:
            index: Bucket index
            
        Returns:
            float: Bucket value
        """
        # Calculate value from index
        # value = 2^(index / 2^scale)
        scale_factor = 2 ** self._scale
        exponent = index / scale_factor
        
        return 2 ** exponent
    
    def get_statistics(self) -> Dict[str, any]:
        """Get histogram statistics.
        
        Returns:
            Dict with statistics
        """
        with self._lock:
            return {
                "name": self.name,
                "description": self.description,
                "unit": self.unit,
                "count": self._count,
                "sum": self._sum,
                "min": self._min,
                "max": self._max,
                "mean": self._sum / self._count if self._count > 0 else 0.0,
                "scale": self._scale,
                "zero_count": self._zero_count,
                "positive_buckets": len(self._positive.counts),
                "negative_buckets": len(self._negative.counts),
                "p50": self.get_percentile(50),
                "p90": self.get_percentile(90),
                "p95": self.get_percentile(95),
                "p99": self.get_percentile(99),
            }
    
    def reset(self) -> None:
        """Reset histogram."""
        with self._lock:
            self._scale = self.max_scale
            self._zero_count = 0
            self._positive = ExponentialBucket(offset=0)
            self._negative = ExponentialBucket(offset=0)
            self._sum = 0.0
            self._count = 0
            self._min = None
            self._max = None
    
    def to_otlp_format(self) -> Dict:
        """Convert to OTLP format.
        
        Returns:
            Dict in OTLP format
        """
        with self._lock:
            return {
                "aggregation_temporality": 2,  # DELTA
                "data_points": [{
                    "attributes": [],
                    "start_time_unix_nano": 0,  # Would be set by SDK
                    "time_unix_nano": 0,  # Would be set by SDK
                    "count": self._count,
                    "sum": self._sum if self._count > 0 else None,
                    "scale": self._scale,
                    "zero_count": self._zero_count,
                    "positive": {
                        "offset": self._positive.offset,
                        "bucket_counts": self._positive.counts
                    },
                    "negative": {
                        "offset": self._negative.offset,
                        "bucket_counts": self._negative.counts
                    },
                    "min": self._min,
                    "max": self._max
                }]
            }


class ExponentialHistogramAggregator:
    """Aggregates multiple exponential histograms."""
    
    def __init__(self, max_scale: int = 20, max_size: int = 160):
        """Initialize aggregator.
        
        Args:
            max_scale: Maximum scale
            max_size: Maximum bucket count
        """
        self.max_scale = max_scale
        self.max_size = max_size
        self._histograms: Dict[str, ExponentialHistogram] = {}
        self._lock = threading.Lock()
    
    def get_or_create(
        self,
        name: str,
        description: str = "",
        unit: str = ""
    ) -> ExponentialHistogram:
        """Get or create histogram.
        
        Args:
            name: Histogram name
            description: Description
            unit: Unit
            
        Returns:
            ExponentialHistogram: Histogram instance
        """
        with self._lock:
            if name not in self._histograms:
                self._histograms[name] = ExponentialHistogram(
                    name=name,
                    description=description,
                    unit=unit,
                    max_scale=self.max_scale,
                    max_size=self.max_size
                )
            
            return self._histograms[name]
    
    def record(self, name: str, value: float, attributes: Optional[Dict] = None) -> None:
        """Record value to named histogram.
        
        Args:
            name: Histogram name
            value: Value to record
            attributes: Optional attributes
        """
        histogram = self.get_or_create(name)
        histogram.record(value, attributes)
    
    def get_all_statistics(self) -> Dict[str, Dict]:
        """Get statistics for all histograms.
        
        Returns:
            Dict mapping histogram names to statistics
        """
        with self._lock:
            return {
                name: hist.get_statistics()
                for name, hist in self._histograms.items()
            }
    
    def reset_all(self) -> None:
        """Reset all histograms."""
        with self._lock:
            for histogram in self._histograms.values():
                histogram.reset()

