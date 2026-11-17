"""
FHIR Client wrapper using fhirpy with connection fail-safe.
"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("FHIRClient")

class FHIRClient:
    def __init__(self, server_url: str = "http://localhost:8080/fhir"):
        self.server_url = server_url
        self._client = None
        self._init_client()

    def _init_client(self):
        try:
            from fhirpy import SyncFHIRClient
            self._client = SyncFHIRClient(self.server_url)
        except Exception as e:
            logger.warning(f"Could not connect to external FHIR server at {self.server_url}: {e}. Mock fallback enabled.")
            self._client = None

    def create(self, resource_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Tạo một FHIR Resource."""
        if self._client:
            try:
                res = self._client.resource(resource_type, **data)
                res.save()
                return res.serialize()
            except Exception as e:
                logger.error(f"Failed to create {resource_type} on FHIR server: {e}")
        # In-memory mock fallback
        if "id" not in data:
            import uuid
            data["id"] = f"{resource_type.lower()}-{uuid.uuid4().hex[:8]}"
        data["resourceType"] = resource_type
        return data

    def get(self, resource_type: str, resource_id: str) -> Optional[Dict[str, Any]]:
        """Lấy một FHIR Resource theo ID."""
        if self._client:
            try:
                res = self._client.reference(resource_type, resource_id).to_resource()
                return res.serialize()
            except Exception as e:
                logger.error(f"Failed to fetch {resource_type}/{resource_id}: {e}")
        return None

# Singleton instance
fhir_client = FHIRClient()

