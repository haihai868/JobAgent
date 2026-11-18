import os
import re
import time
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.taxonomy import TaxonomySkill, TaxonomyAlias


def _slugify_canonical(name: str) -> str:
    s = name.lower().strip()
    s = s.replace("c++", "cplusplus").replace("c#", "csharp").replace("f#", "fsharp").replace(".net", "dotnet")
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_") or "unknown_skill"


class LightcastOpenSkillClient:
    """
    Client for Lightcast Open Skills Free API (OAuth2 `emsi_open` scope).
    Operates gracefully in offline_seed_mode when credentials are not configured.
    """

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        auth_url: Optional[str] = None,
        api_base_url: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        self._explicit_creds = bool(client_id and client_secret)
        self.client_id = client_id if client_id is not None else (os.getenv("LIGHTCAST_CLIENT_ID") or settings.LIGHTCAST_CLIENT_ID)
        self.client_secret = client_secret if client_secret is not None else (os.getenv("LIGHTCAST_CLIENT_SECRET") or settings.LIGHTCAST_CLIENT_SECRET)
        self.auth_url = auth_url or settings.LIGHTCAST_AUTH_URL
        self.api_base_url = (api_base_url or settings.LIGHTCAST_API_BASE_URL).rstrip("/")
        self._http_client = http_client
        self._access_token: Optional[str] = None
        self._token_expiry: float = 0.0

    def is_configured(self) -> bool:
        """Check whether Lightcast API credentials are configured and active."""
        if not self._explicit_creds and os.getenv("TESTING") == "1":
            return False
        return bool(self.client_id and self.client_secret)

    def authenticate(self) -> Optional[str]:
        """Obtain and cache an OAuth2 access token with scope `emsi_open`."""
        if not self.is_configured():
            return None

        if self._access_token and time.time() < (self._token_expiry - 30):
            return self._access_token

        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
            "scope": "emsi_open",
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        try:
            if self._http_client is not None:
                resp = self._http_client.post(self.auth_url, data=payload, headers=headers, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(self.auth_url, data=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            token = data.get("access_token")
            expires_in = int(data.get("expires_in", 3600))
            if token:
                self._access_token = token
                self._token_expiry = time.time() + expires_in
                return token
        except Exception:
            return None
        return None

    def fetch_remote_skills(self, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        """
        Fetch skills from Lightcast Open Skills REST API.
        Returns normalized dicts ready for persistence or [] in offline mode.
        """
        if not self.is_configured():
            return []

        token = self.authenticate()
        if not token:
            return []

        url = f"{self.api_base_url}/skills"
        params: Dict[str, Any] = {
            "limit": limit,
            "fields": "id,name,type,category,subcategory",
        }
        if query:
            params["q"] = query
        headers = {"Authorization": f"Bearer {token}"}

        try:
            if self._http_client is not None:
                resp = self._http_client.get(url, params=params, headers=headers, timeout=20.0)
            else:
                with httpx.Client(timeout=20.0) as client:
                    resp = client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            raw_data = resp.json().get("data", [])
        except Exception:
            return []

        normalized: List[Dict[str, Any]] = []
        for item in raw_data:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            display_name = str(item["name"]).strip()
            skill_type_obj = item.get("type") or {}
            skill_type = str(skill_type_obj.get("id", "ST1")) if isinstance(skill_type_obj, dict) else "ST1"
            cat_obj = item.get("category") or {}
            cat_name = str(cat_obj.get("name", "General Technology")) if isinstance(cat_obj, dict) else "General Technology"
            subcat_obj = item.get("subcategory") or {}
            subcat_name = str(subcat_obj.get("name", cat_name)) if isinstance(subcat_obj, dict) else cat_name

            canonical_name = _slugify_canonical(display_name)
            normalized.append({
                "taxonomy_id": item.get("id"),
                "canonical_name": canonical_name,
                "display_name": display_name,
                "skill_type": skill_type,
                "category_id": _slugify_canonical(subcat_name),
                "category_title": subcat_name,
                "category": "soft" if skill_type == "ST2" else "technical",
                "is_umbrella": False,
                "is_hot_tech": False,
                "source": "LIGHTCAST_OPEN",
                "aliases": [display_name.lower()],
            })
        return normalized

    def sync_to_db(self, db: Session, query: str = "", limit: int = 50) -> Dict[str, Any]:
        """
        Sync skills from Lightcast Open Skills Free API into `taxonomy_skills` & `taxonomy_aliases`.
        """
        if not self.is_configured():
            return {"mode": "offline_seed_mode", "synced_count": 0}

        remote_items = self.fetch_remote_skills(query=query, limit=limit)
        synced_count = 0

        for item in remote_items:
            canonical = item["canonical_name"]
            existing = db.query(TaxonomySkill).filter(TaxonomySkill.canonical_name == canonical).first()
            if existing:
                if item.get("taxonomy_id") and not existing.taxonomy_id:
                    existing.taxonomy_id = item["taxonomy_id"]
                continue

            skill_row = TaxonomySkill(
                canonical_name=canonical,
                display_name=item["display_name"],
                taxonomy_id=item.get("taxonomy_id"),
                skill_type=item.get("skill_type", "ST1"),
                category_id=item.get("category_id"),
                category_title=item.get("category_title"),
                category=item.get("category", "technical"),
                is_umbrella=bool(item.get("is_umbrella", False)),
                is_hot_tech=bool(item.get("is_hot_tech", False)),
                source="LIGHTCAST_OPEN",
            )
            db.add(skill_row)
            db.flush()

            alias_key = item["display_name"].lower().strip()
            if not db.query(TaxonomyAlias).filter(TaxonomyAlias.alias_name == alias_key).first():
                db.add(TaxonomyAlias(alias_name=alias_key, raw_alias=item["display_name"], skill_id=skill_row.id))
            synced_count += 1

        if synced_count > 0:
            db.commit()

        return {"mode": "live_api", "synced_count": synced_count}
