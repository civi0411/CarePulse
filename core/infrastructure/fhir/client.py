"""
FHIR Client wrapper using fhirpy with connection fail-safe.
"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("FHIRClient")

class FHIRClient:
    def __init__(self, server_url: str = "http://localhost:8080/fhir", allow_insecure_http: bool = False):
        self.server_url = server_url
        self.allow_insecure_http = allow_insecure_http
        self._validate_security()
        self._client = None
        self._init_client()

    def _validate_security(self) -> None:
        url_lower = self.server_url.lower()
        is_local = "localhost" in url_lower or "127.0.0.1" in url_lower or "::1" in url_lower
        if not is_local and not url_lower.startswith("https://"):
            if not self.allow_insecure_http:
                raise ValueError(
                    f"External FHIR endpoint '{self.server_url}' must use HTTPS to prevent cleartext transmission of clinical data."
                )
            logger.warning(f"INSECURE: External FHIR endpoint '{self.server_url}' is using plain HTTP.")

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


from core.domain.ports import EncounterRepository
from core.domain.encounter import Encounter
from core.infrastructure.fhir.mapper import fhir_mapper


class FHIREncounterRepository(EncounterRepository):
    """Adapter triển khai EncounterRepository qua giao thức HL7 FHIR R4."""

    def __init__(self, fhir_client: Optional[FHIRClient] = None):
        self.client = fhir_client or FHIRClient()
        self._bundles: Dict[str, Dict[str, Any]] = {}

    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        if encounter_id in self._bundles:
            return fhir_mapper.fhir_bundle_to_encounter(self._bundles[encounter_id])
        # Try fetching from FHIR server
        bundle = self.client.get("Bundle", f"bundle-{encounter_id}")
        if bundle:
            return fhir_mapper.fhir_bundle_to_encounter(bundle)
        return None

    def get_by_patient_id(self, patient_id: str) -> list[Encounter]:
        res: list[Encounter] = []
        for b in self._bundles.values():
            enc = fhir_mapper.fhir_bundle_to_encounter(b)
            if enc.patient_id == patient_id:
                res.append(enc)
        return res

    def save(self, encounter: Encounter) -> None:
        bundle = fhir_mapper.encounter_to_fhir_bundle(encounter)
        self._bundles[encounter.encounter_id] = bundle
        self.client.create("Bundle", bundle)

    def list_encounters(self, limit: int = 50) -> list[Encounter]:
        return [fhir_mapper.fhir_bundle_to_encounter(b) for b in list(self._bundles.values())[:limit]]

