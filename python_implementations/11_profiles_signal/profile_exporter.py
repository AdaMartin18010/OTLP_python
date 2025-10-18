"""Profile Exporters for sending profile data to backends."""

from typing import List
from abc import ABC, abstractmethod
import json
from enum import Enum

from .profiles_provider import ProfileData


class ProfileExportResult(Enum):
    """Result of profile export."""
    SUCCESS = 0
    FAILURE = 1


class ProfileExporter(ABC):
    """Abstract base class for profile exporters."""
    
    @abstractmethod
    def export(self, profiles: List[ProfileData]) -> ProfileExportResult:
        """Export profiles.
        
        Args:
            profiles: List of ProfileData to export
            
        Returns:
            ProfileExportResult: Export result
        """
        pass
    
    def shutdown(self) -> None:
        """Shutdown the exporter."""
        pass


class ConsoleProfileExporter(ProfileExporter):
    """Exports profiles to console (for debugging)."""
    
    def __init__(self, verbose: bool = False):
        """Initialize console exporter.
        
        Args:
            verbose: Whether to print detailed information
        """
        self.verbose = verbose
    
    def export(self, profiles: List[ProfileData]) -> ProfileExportResult:
        """Export profiles to console.
        
        Args:
            profiles: List of ProfileData to export
            
        Returns:
            ProfileExportResult: Export result
        """
        for profile in profiles:
            print(f"\n{'='*80}")
            print(f"Profile: {profile.profile_type}")
            print(f"Timestamp: {profile.timestamp}")
            print(f"Duration: {profile.duration_nanos / 1e9:.3f}s")
            print(f"Samples: {len(profile.samples)}")
            
            if self.verbose:
                print(f"\nAttributes:")
                for key, value in profile.attributes.items():
                    print(f"  {key}: {value}")
                
                print(f"\nTop Samples:")
                for i, sample in enumerate(profile.samples[:10], 1):
                    print(f"  {i}. {sample}")
            
            print(f"{'='*80}\n")
        
        return ProfileExportResult.SUCCESS


class OTLPProfileExporter(ProfileExporter):
    """Exports profiles using OTLP protocol."""
    
    def __init__(
        self,
        endpoint: str = "http://localhost:4318/v1/profiles",
        headers: dict = None,
        timeout: int = 10
    ):
        """Initialize OTLP profile exporter.
        
        Args:
            endpoint: OTLP endpoint URL
            headers: HTTP headers
            timeout: Request timeout in seconds
        """
        self.endpoint = endpoint
        self.headers = headers or {}
        self.timeout = timeout
    
    def export(self, profiles: List[ProfileData]) -> ProfileExportResult:
        """Export profiles using OTLP.
        
        Args:
            profiles: List of ProfileData to export
            
        Returns:
            ProfileExportResult: Export result
        """
        try:
            # Convert profiles to OTLP format
            otlp_data = self._to_otlp_format(profiles)
            
            # TODO: Send HTTP request to OTLP endpoint
            # For now, just print (would use requests in production)
            if self.endpoint:
                print(f"[OTLP] Would export {len(profiles)} profiles to {self.endpoint}")
            
            return ProfileExportResult.SUCCESS
        except Exception as e:
            print(f"Error exporting profiles: {e}")
            return ProfileExportResult.FAILURE
    
    def _to_otlp_format(self, profiles: List[ProfileData]) -> dict:
        """Convert profiles to OTLP format.
        
        Args:
            profiles: List of ProfileData
            
        Returns:
            dict: OTLP formatted data
        """
        resource_profiles = []
        
        for profile in profiles:
            resource_profile = {
                "resource": profile.resource,
                "scope_profiles": [{
                    "scope": {
                        "name": profile.attributes.get("profiler.name", "unknown"),
                        "version": "1.0.0"
                    },
                    "profiles": [{
                        "profile_id": str(hash(profile.timestamp)),
                        "start_time_unix_nano": int(profile.timestamp.timestamp() * 1e9),
                        "duration_nanos": profile.duration_nanos,
                        "profile_type": profile.profile_type,
                        "samples": profile.samples,
                        "attributes": [
                            {"key": k, "value": {"string_value": str(v)}}
                            for k, v in profile.attributes.items()
                        ]
                    }]
                }]
            }
            resource_profiles.append(resource_profile)
        
        return {
            "resource_profiles": resource_profiles
        }


class FileProfileExporter(ProfileExporter):
    """Exports profiles to a file."""
    
    def __init__(self, filename: str = "profiles.json"):
        """Initialize file exporter.
        
        Args:
            filename: Output filename
        """
        self.filename = filename
    
    def export(self, profiles: List[ProfileData]) -> ProfileExportResult:
        """Export profiles to file.
        
        Args:
            profiles: List of ProfileData to export
            
        Returns:
            ProfileExportResult: Export result
        """
        try:
            data = []
            
            for profile in profiles:
                data.append({
                    "timestamp": profile.timestamp.isoformat(),
                    "profile_type": profile.profile_type,
                    "duration_nanos": profile.duration_nanos,
                    "samples": profile.samples,
                    "attributes": profile.attributes,
                    "resource": profile.resource
                })
            
            with open(self.filename, 'a') as f:
                for item in data:
                    json.dump(item, f)
                    f.write('\n')
            
            return ProfileExportResult.SUCCESS
        except Exception as e:
            print(f"Error writing profiles to file: {e}")
            return ProfileExportResult.FAILURE

