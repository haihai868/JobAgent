"""
Multi-Tier Memory Management for JobAgent (LangGraph).

Architecture:
- Tầng 2 (Short-term Session Memory):
  1. Context Eviction / Message Pruning (filtering internal worker outputs).
  2. Sliding Window Buffer (keeping K most recent user-assistant dialogue turns).
  3. Incremental Conversation Summarization (compressing older turns into session_summary).
  4. Token Budgeting (preventing context window explosion and reducing latency).

- Tầng 3 (Long-term Persistent Memory):
  1. Hybrid Storage: Combines explicit Domain DB (`CandidateProfile`, `SavedJob`) with
     LangGraph's `Store` (`PersistentLongTermStore` backed by SQLite) for cross-thread persistence.
  2. Semantic Memory (`(user_id, "preferences")`): Implicit & explicit user preferences
     (locations, workplace_type, min_salary, preferred_skills, target_roles, career_notes).
  3. Episodic Memory (`(user_id, "episodic")`): Past interaction milestones, analyzed/saved jobs.
  4. Automatic Preference Extraction & System Prompt Memory Injection across all threads.
"""

import json
import logging
import os
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Tuple, Optional, Dict, Any
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.store.memory import InMemoryStore

from app.integrations.llm import model, is_llm_configured

logger = logging.getLogger(__name__)

# Default constants based on system specifications
DEFAULT_WINDOW_SIZE = 6  # 3 full Human <-> Assistant dialogue turns
MAX_TOKEN_BUDGET = 3000
SUMMARIZATION_THRESHOLD = 6
SUMMARY_BATCH_SIZE = 4  # Summarize only when >= 4 newly evicted messages accumulate
MAX_EPISODIC_EVENTS = 10
LTM_CACHE_TTL_SECONDS = 60.0

# Resolve default SQLite path relative to backend/ (or AGENT_MEMORY_DB_PATH override for isolated tests)
_BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_MEMORY_DB_PATH = os.getenv("AGENT_MEMORY_DB_PATH") or str(_BACKEND_DIR / "chat_history.sqlite")

# In-memory LTM block cache: {(user_id, store_id): (expires_at, block_text)}
_LTM_BLOCK_CACHE: Dict[Tuple[str, int], Tuple[float, str]] = {}
_LTM_CACHE_LOCK = threading.Lock()


def invalidate_long_term_memory_cache(user_id: Optional[str] = None) -> None:
    """Invalidate cached Long-Term Memory blocks for a user (or all users if None)."""
    with _LTM_CACHE_LOCK:
        if user_id is None:
            _LTM_BLOCK_CACHE.clear()
            return
        uid_str = str(user_id)
        keys_to_delete = [k for k in _LTM_BLOCK_CACHE if k[0] == uid_str]
        for k in keys_to_delete:
            _LTM_BLOCK_CACHE.pop(k, None)


# =====================================================================
# TẦNG 3: LONG-TERM PERSISTENT MEMORY STORE (SQLite + LangGraph Store)
# =====================================================================

class PersistentLongTermStore(InMemoryStore):
    """
    LangGraph-compatible Store backed by SQLite for durable cross-thread Long-Term Memory.
    Persists namespaces like `(user_id, "preferences")` and `(user_id, "episodic")` across restarts.
    """

    def __init__(self, db_path: str = DEFAULT_MEMORY_DB_PATH) -> None:
        super().__init__()
        self.db_path = db_path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=30.0)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA synchronous=NORMAL;")
        self._init_table()
        self._load_from_disk()

    def _init_table(self) -> None:
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS long_term_memory_store (
                        namespace TEXT NOT NULL,
                        key TEXT NOT NULL,
                        value_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (namespace, key)
                    )
                    """
                )

    def _load_from_disk(self) -> None:
        with self._lock:
            cursor = self._conn.cursor()
            cursor.execute("SELECT namespace, key, value_json FROM long_term_memory_store")
            for ns_str, key, val_json in cursor.fetchall():
                try:
                    ns_tuple = tuple(json.loads(ns_str))
                    val_dict = json.loads(val_json)
                    super().put(ns_tuple, key, val_dict)
                except Exception:
                    continue

    def put(
        self,
        namespace: Tuple[str, ...],
        key: str,
        value: Dict[str, Any],
        index: Optional[Any] = None,
        *,
        ttl: Optional[float] = None,
    ) -> None:
        ns_str = json.dumps(list(namespace))
        val_json = json.dumps(value, ensure_ascii=False, default=str)
        now_str = datetime.now(timezone.utc).isoformat()
        with self._lock:
            super().put(namespace, key, value, index=index, ttl=ttl)
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO long_term_memory_store (namespace, key, value_json, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(namespace, key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at = excluded.updated_at
                    """,
                    (ns_str, key, val_json, now_str),
                )

    def delete(self, namespace: Tuple[str, ...], key: str) -> None:
        ns_str = json.dumps(list(namespace))
        with self._lock:
            super().delete(namespace, key)
            with self._conn:
                self._conn.execute(
                    "DELETE FROM long_term_memory_store WHERE namespace = ? AND key = ?",
                    (ns_str, key),
                )


# Singleton store instance used by LangGraph and memory helpers
long_term_store = PersistentLongTermStore(DEFAULT_MEMORY_DB_PATH)


def get_user_long_term_preferences(
    user_id: str,
    store: Optional[PersistentLongTermStore] = None,
) -> Dict[str, Any]:
    """Retrieve cross-thread user preferences from Long-Term Store."""
    if not user_id:
        return {}
    active_store = store or long_term_store
    item = active_store.get((str(user_id), "preferences"), "user_prefs")
    if item and isinstance(item.value, dict):
        return dict(item.value)
    return {}


def save_user_long_term_preferences(
    user_id: str,
    prefs_update: Dict[str, Any],
    store: Optional[PersistentLongTermStore] = None,
    *,
    remove_locations: Optional[List[str]] = None,
    remove_skills: Optional[List[str]] = None,
    remove_roles: Optional[List[str]] = None,
    clear_workplace_type: bool = False,
) -> Dict[str, Any]:
    """Merge, negate/override, and persist user preferences into Long-Term Store."""
    has_removals = bool(remove_locations or remove_skills or remove_roles or clear_workplace_type)
    if not user_id or (not prefs_update and not has_removals):
        return get_user_long_term_preferences(user_id, store=store)

    active_store = store or long_term_store
    current = get_user_long_term_preferences(user_id, store=active_store)

    if clear_workplace_type and "workplace_type" not in (prefs_update or {}):
        current.pop("workplace_type", None)

    removal_map = {
        "preferred_locations": {str(x).strip().lower() for x in (remove_locations or []) if str(x).strip()},
        "preferred_skills": {str(x).strip().lower() for x in (remove_skills or []) if str(x).strip()},
        "target_roles": {str(x).strip().lower() for x in (remove_roles or []) if str(x).strip()},
    }
    for field_name, rem_set in removal_map.items():
        if rem_set and isinstance(current.get(field_name), list):
            current[field_name] = [
                elem for elem in current[field_name] if str(elem).strip().lower() not in rem_set
            ]
            if not current[field_name]:
                current.pop(field_name, None)

    # Merge list fields uniquely
    list_fields = {
        "target_roles",
        "preferred_locations",
        "preferred_skills",
        "disliked_companies",
        "career_notes",
    }
    for k, v in (prefs_update or {}).items():
        if v is None:
            continue
        if k in list_fields and isinstance(v, list):
            existing_list = current.get(k, [])
            if not isinstance(existing_list, list):
                existing_list = []
            existing_lower = {str(x).strip().lower() for x in existing_list}
            rem_set = removal_map.get(k, set())
            merged = list(existing_list)
            for elem in v:
                elem_s = str(elem).strip()
                if elem_s and elem_s.lower() not in existing_lower and elem_s.lower() not in rem_set:
                    merged.append(elem_s)
                    existing_lower.add(elem_s.lower())
            if merged:
                current[k] = merged
        else:
            current[k] = v

    active_store.put((str(user_id), "preferences"), "user_prefs", current)
    invalidate_long_term_memory_cache(str(user_id))
    return current


def record_episodic_event(
    user_id: str,
    event_type: str,
    summary: str,
    metadata: Optional[Dict[str, Any]] = None,
    store: Optional[PersistentLongTermStore] = None,
) -> List[Dict[str, Any]]:
    """Record a significant user interaction milestone in Episodic Memory."""
    if not user_id or not summary:
        return []
    active_store = store or long_term_store
    item = active_store.get((str(user_id), "episodic"), "history")
    events: List[Dict[str, Any]] = []
    if item and isinstance(item.value, dict):
        events = list(item.value.get("events", []))

    new_event = {
        "type": event_type,
        "event_type": event_type,
        "summary": summary,
        "metadata": metadata or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    # Avoid duplicate consecutive summaries
    if not events or events[-1].get("summary") != summary:
        events.append(new_event)

    # Keep only most recent MAX_EPISODIC_EVENTS
    if len(events) > MAX_EPISODIC_EVENTS:
        events = events[-MAX_EPISODIC_EVENTS:]

    active_store.put((str(user_id), "episodic"), "history", {"events": events})
    invalidate_long_term_memory_cache(str(user_id))
    return events


def get_user_episodic_events(
    user_id: str,
    limit: int = 5,
    store: Optional[PersistentLongTermStore] = None,
) -> List[Dict[str, Any]]:
    """Get recent episodic interaction events for a user."""
    if not user_id:
        return []
    active_store = store or long_term_store
    item = active_store.get((str(user_id), "episodic"), "history")
    if item and isinstance(item.value, dict):
        events = item.value.get("events", [])
        if isinstance(events, list):
            return events[-limit:]
    return []


def clear_user_long_term_memory(
    user_id: str,
    store: Optional[PersistentLongTermStore] = None,
) -> None:
    """Clear stored conversational preferences and episodic history for a user."""
    if not user_id:
        return
    active_store = store or long_term_store
    active_store.delete((str(user_id), "preferences"), "user_prefs")
    active_store.delete((str(user_id), "episodic"), "history")
    invalidate_long_term_memory_cache(str(user_id))


# Known catalogs for fast deterministic extraction of implicit preferences (VN-only LTM location scope)
_LOCATION_PATTERNS = {
    "Hanoi": [r"\bhà nội\b", r"\bha noi\b", r"\bhanoi\b", r"\bhn\b"],
    "Ho Chi Minh City": [r"\btp\.?\s*hcm\b", r"\bhồ chí minh\b", r"\bho chi minh\b", r"\bsài gòn\b", r"\bsai gon\b", r"\bhcm\b", r"\bhcmc\b"],
    "Da Nang": [r"\bđà nẵng\b", r"\bda nang\b", r"\bdanang\b"],
    "Hai Phong": [r"\bhải phòng\b", r"\bhai phong\b"],
    "Can Tho": [r"\bcần thơ\b", r"\bcan tho\b"],
    "Hue": [r"\bthừa thiên huế\b", r"\bthua thien hue\b", r"\btp\.?\s*huế\b", r"(?:ở|tại|sang|tới|về|bỏ)\s+huế\b"],
    "Binh Duong": [r"\bbình dương\b", r"\bbinh duong\b"],
    "Bac Ninh": [r"\bbắc ninh\b", r"\bbac ninh\b"],
    "Dong Nai": [r"\bđồng nai\b", r"\bdong nai\b", r"\bbiên hòa\b", r"\bbien hoa\b"],
}

_CANONICAL_SKILL_DISPLAY_OVERRIDES = {
    "aws": "AWS",
    "google_cloud_platform": "GCP",
    "golang": "Golang",
    "dotnet": ".NET",
}

_SAFE_SHORT_SKILL_KEYS = {
    "cplusplus", "csharp", "dotnet", "sql", "aws", "gcp", "php", "git", "vue", "dbt", "ios", "etl", "nlp", "rag",
}

_AMBIGUOUS_SINGLE_TOKENS = {
    "go", "c", "r", "ai", "ml", "ui", "ux", "bi", "qa", "pm", "ba", "it", "hr",
    "db", "os", "io", "js", "ts", "py", "ci", "cd", "pr", "ok",
    "rest", "api", "app", "web", "data", "code", "dev", "ops", "test", "agile", "lead", "cloud",
    "excel", "word", "product", "design",
}

_ROLE_CATALOG = {
    "Backend Developer": [r"\bbackend\s*(?:developer|engineer|dev)?\b"],
    "Frontend Developer": [r"\bfrontend\s*(?:developer|engineer|dev)?\b"],
    "Fullstack Developer": [r"\bfull\s*-?\s*stack\s*(?:developer|engineer|dev)?\b"],
    "AI Engineer": [r"\bai\s*(?:engineer|developer)\b", r"\bml\s*engineer\b"],
    "Data Engineer": [r"\bdata\s*engineer\b"],
    "DevOps Engineer": [r"\bdevops\s*(?:engineer)?\b"],
}


_PREFERENCE_INTENT_CUES = (
    "mình là", "tôi là", "em là",
    "mình muốn", "tôi muốn", "em muốn",
    "chỉ muốn", "chỉ tìm", "chỉ quan tâm", "chỉ làm", "chỉ nhận", "ưu tiên",
    "kỳ vọng", "mong muốn", "tối thiểu",
    "không thích", "né ", "thích ", "sở thích",
    "không muốn ", "không ở", "không làm onsite", "không làm hybrid", "không làm remote",
    "không dùng", "bỏ kỹ năng", "chuyển sang", "đổi sang", "thay bằng", "đổi ý",
    "lương trên", "lương từ", "trở lên",
    "i am", "i'm", "i prefer", "i want", "only interested", "remote only", "minimum salary",
    "looking for", "no longer want", "switch to", "don't want",
)

_NEGATION_CLAUSE_CUES = (
    "không muốn", "không còn muốn", "không ở", "không làm", "không thích", "không dùng",
    "ngừng", "hủy", "bỏ ", "loại bỏ", "don't want", "no longer", "stop ", "drop ", "remove ", "avoid ",
)

_POSITIVE_SWITCH_SPLIT_RE = re.compile(
    r"\b(?:chuyển sang|đổi sang|thay bằng|switch to|instead(?:\s+of)?)\b",
    flags=re.IGNORECASE,
)


def _has_long_term_preference_intent(text_lower: str) -> bool:
    """Return True only when text states persistent personal identity or preferences, not casual search."""
    if any(cue in text_lower for cue in _PREFERENCE_INTENT_CUES):
        return True
    if re.search(r"\bbỏ\s+[a-zA-ZÀ-ỹ0-9\+\#\.]{2,}", text_lower):
        return True
    return False


def _clean_ltm_skill_display(canonical_name: str, display_name: str) -> str:
    """Normalize Lightcast display names for clean, human-friendly LTM display."""
    if canonical_name in _CANONICAL_SKILL_DISPLAY_OVERRIDES:
        return _CANONICAL_SKILL_DISPLAY_OVERRIDES[canonical_name]
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", str(display_name or "")).strip()
    return cleaned or display_name


def _extract_taxonomy_skills_from_text(text: str) -> List[str]:
    """Extract canonical technical skills in O(1) via TaxonomyService RAM cache without false positives."""
    if not text:
        return []
    from app.services.taxonomy_service import TaxonomyService, clean_lookup_key

    TaxonomyService.ensure_initialized(None)
    tokens = re.findall(r"(?:\.[a-zA-Z0-9]+|[\w\+\#]+(?:[\.\-][\w\+\#]+)*)", text, flags=re.UNICODE)
    found: List[str] = []
    seen_canon: set[str] = set()

    def _register_canonical(canon: str) -> None:
        if canon in seen_canon:
            return
        dto = TaxonomyService._skills_by_canonical.get(canon)
        if not dto or dto.category != "technical":
            return
        seen_canon.add(canon)
        found.append(_clean_ltm_skill_display(dto.canonical_name, dto.display_name))

    # Contextual explicit forms for ambiguous short languages (e.g., "go developer", "ngôn ngữ go")
    text_lower = text.lower()
    if re.search(r"\b(?:golang|go\s+(?:developer|engineer|dev|lang|language)|ngôn\s+ngữ\s+go)\b", text_lower):
        _register_canonical("golang")
    if re.search(r"\bngôn\s+ngữ\s+c\b", text_lower):
        dto_c = TaxonomyService._lookup_in_ram("c")
        if dto_c:
            _register_canonical(dto_c.canonical_name)

    n_tokens = len(tokens)
    for i in range(n_tokens):
        for n in (3, 2, 1):
            if i + n > n_tokens:
                continue
            phrase = " ".join(tokens[i : i + n])
            key = clean_lookup_key(phrase)
            if not key:
                continue
            if n == 1:
                raw_l = tokens[i].lower()
                if raw_l in _AMBIGUOUS_SINGLE_TOKENS or (len(key) < 3 and key not in _SAFE_SHORT_SKILL_KEYS):
                    continue
            canon = TaxonomyService._alias_to_canonical.get(key) or TaxonomyService._alias_to_canonical.get(
                key.replace(" ", "")
            )
            if canon:
                _register_canonical(canon)
    return found


def _extract_locations_from_text(text_lower: str) -> List[str]:
    """Extract canonical Vietnam locations only (non-VN cities are ignored in LTM)."""
    locations: List[str] = []
    for canonical_loc, patterns in _LOCATION_PATTERNS.items():
        if any(re.search(p, text_lower) for p in patterns):
            locations.append(canonical_loc)
    return locations


def _split_preference_clauses(text: str) -> List[Tuple[str, bool]]:
    """
    Split user utterance into sub-clauses paired with `is_negated`.
    Handles switch transitions like "không muốn ở Hà Nội nữa, chuyển sang TP.HCM".
    """
    raw_chunks = [c.strip() for c in re.split(r"[,;!\n]+|\.(?=\s|$)", text) if c and c.strip()]
    clauses: List[Tuple[str, bool]] = []
    for chunk in raw_chunks:
        parts = _POSITIVE_SWITCH_SPLIT_RE.split(chunk)
        for idx, part in enumerate(parts):
            p = part.strip()
            if not p:
                continue
            if idx > 0:
                # Portion after "chuyển sang" / "switch to" is an affirmative replacement
                clauses.append((p, False))
                continue
            subparts = re.split(
                r"\b(?:và|nhưng|mà|and|but)\s+(?=(?:không|no longer|don't|bỏ)\b)",
                p,
                flags=re.IGNORECASE,
            )
            for sp in subparts:
                sp_clean = sp.strip()
                if not sp_clean:
                    continue
                sp_l = sp_clean.lower()
                is_neg = any(neg in sp_l for neg in _NEGATION_CLAUSE_CUES)
                clauses.append((sp_clean, is_neg))
    return clauses


def extract_and_save_user_preferences(
    user_id: str,
    text: str,
    store: Optional[PersistentLongTermStore] = None,
) -> Dict[str, Any]:
    """
    Automatically extract implicit user preferences (and preference negations/overrides)
    from conversational input and persist them into Long-Term Memory Store.
    Only persists when the message expresses explicit identity or long-term preference cues.
    """
    if not user_id or not text or text.strip().startswith("/"):
        return get_user_long_term_preferences(user_id, store=store)

    text_lower = text.lower()
    if not _has_long_term_preference_intent(text_lower):
        return get_user_long_term_preferences(user_id, store=store)

    extracted: Dict[str, Any] = {}
    remove_locations: List[str] = []
    remove_skills: List[str] = []
    clear_workplace_type = False

    aff_locations: List[str] = []
    aff_skills: List[str] = []
    aff_workplace: Optional[str] = None

    for clause_text, is_negated in _split_preference_clauses(text):
        c_lower = clause_text.lower()
        clause_locs = _extract_locations_from_text(c_lower)
        clause_skills = _extract_taxonomy_skills_from_text(clause_text)

        clause_wp: Optional[str] = None
        if any(k in c_lower for k in ("remote", "làm từ xa", "work from home", "wfh")):
            clause_wp = "Remote"
        elif any(k in c_lower for k in ("hybrid", "linh hoạt")):
            clause_wp = "Hybrid"
        elif any(k in c_lower for k in ("onsite", "on-site", "tại văn phòng")):
            clause_wp = "Onsite"

        if is_negated:
            for loc in clause_locs:
                if loc not in remove_locations:
                    remove_locations.append(loc)
            for sk in clause_skills:
                if sk not in remove_skills:
                    remove_skills.append(sk)
            if clause_wp is not None:
                clear_workplace_type = True
        else:
            for loc in clause_locs:
                if loc not in aff_locations:
                    aff_locations.append(loc)
            for sk in clause_skills:
                if sk not in aff_skills:
                    aff_skills.append(sk)
            if clause_wp is not None:
                aff_workplace = clause_wp

    aff_loc_set = {x.lower() for x in remove_locations}
    aff_locations = [x for x in aff_locations if x.lower() not in aff_loc_set]
    rem_sk_set = {x.lower() for x in remove_skills}
    aff_skills = [x for x in aff_skills if x.lower() not in rem_sk_set]

    if aff_locations:
        extracted["preferred_locations"] = aff_locations
    if aff_skills:
        extracted["preferred_skills"] = aff_skills
    if aff_workplace:
        extracted["workplace_type"] = aff_workplace
        clear_workplace_type = False

    # 3. Minimum Salary (USD first to avoid confusion with VND millions, then VND)
    sal_match_usd = re.search(
        r"(?:\$\s*(\d{3,5})|(\d{3,5})\s*(?:usd|\$))",
        text_lower,
    )
    if sal_match_usd:
        raw_usd = sal_match_usd.group(1) or sal_match_usd.group(2)
        val_usd = int(raw_usd)
        if 200 <= val_usd <= 50000:
            extracted["min_salary"] = val_usd
            extracted["min_salary_currency"] = "USD"
    else:
        sal_match_vnd = re.search(
            r"(?:lương|mức lương|tối thiểu|trên|từ|>|>=)\s*(\d{1,3})\s*(?:triệu|tr\b|m\b|củ)",
            text_lower,
        )
        if not sal_match_vnd:
            sal_match_vnd = re.search(r"(\d{1,3})\s*(?:triệu|tr\b|m\b|củ)\s*(?:trở lên|tối thiểu)?", text_lower)
        if sal_match_vnd:
            val = int(sal_match_vnd.group(1))
            if 5 <= val <= 200:
                extracted["min_salary"] = val * 1_000_000
                extracted["min_salary_currency"] = "VND"

    # 5. Target Roles
    roles = []
    for canonical_role, patterns in _ROLE_CATALOG.items():
        if any(re.search(p, text_lower) for p in patterns):
            roles.append(canonical_role)
    if roles:
        extracted["target_roles"] = roles

    # 6. Career notes / company preferences
    notes = []
    if "không thích outsource" in text_lower or "né outsource" in text_lower:
        notes.append("Không thích môi trường Outsource")
    if "thích product" in text_lower or "công ty product" in text_lower or "ưu tiên product" in text_lower:
        notes.append("Ưu tiên công ty Product")
    if notes:
        extracted["career_notes"] = notes

    if extracted or remove_locations or remove_skills or clear_workplace_type:
        return save_user_long_term_preferences(
            user_id,
            extracted,
            store=store,
            remove_locations=remove_locations or None,
            remove_skills=remove_skills or None,
            clear_workplace_type=clear_workplace_type,
        )
    return get_user_long_term_preferences(user_id, store=store)


def _fetch_domain_profile_and_saved_summary(user_id: str) -> Dict[str, Any]:
    """Fetch explicit CandidateProfile and SavedJobs from the relational DB if available."""
    result: Dict[str, Any] = {}
    if not user_id:
        return result
    try:
        user_uuid = uuid.UUID(str(user_id))
    except ValueError:
        return result

    db = None
    should_close = False
    try:
        from app.core.database import acquire_db_session, release_db_session
        from app.core.text_utils import extract_skill_names
        from app.models.profile import CandidateProfile
        from app.models.saved_job import SavedJob
        from app.models.job import Job

        db, should_close = acquire_db_session()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_uuid).first()
        if profile:
            if profile.target_roles:
                result["profile_roles"] = list(profile.target_roles)[:5]
            if profile.skills:
                result["profile_skills"] = extract_skill_names(profile.skills)[:10]
            if profile.summary:
                result["profile_summary"] = str(profile.summary)[:180]

        saved_rows = (
            db.query(SavedJob, Job)
            .join(Job, SavedJob.job_id == Job.id)
            .filter(SavedJob.user_id == user_uuid)
            .order_by(SavedJob.created_at.desc())
            .limit(5)
            .all()
        )
        if saved_rows:
            result["saved_jobs"] = [f"{job.title} ({job.company}) [job_id: {job.id}]" for _, job in saved_rows]
    except Exception:
        logger.warning("Failed to fetch domain profile/saved jobs summary for user_id=%s", user_id, exc_info=True)
    finally:
        if db is not None:
            from app.core.database import release_db_session
            release_db_session(db, should_close)
    return result


def build_long_term_memory_block(
    user_id: Optional[str],
    store: Optional[PersistentLongTermStore] = None,
) -> str:
    """
    Build a compact Long-Term Memory context block (<= 300 tokens) combining:
    1. Explicit CandidateProfile & SavedJobs from Domain DB.
    2. Implicit user preferences from PersistentLongTermStore.
    3. Recent episodic events from PersistentLongTermStore.
    """
    if not user_id:
        return ""

    active_store = store or long_term_store
    cache_key = (str(user_id), id(active_store))
    now = time.monotonic()
    with _LTM_CACHE_LOCK:
        cached = _LTM_BLOCK_CACHE.get(cache_key)
    if cached and now < cached[0]:
        return cached[1]

    domain_info = _fetch_domain_profile_and_saved_summary(str(user_id))
    prefs = get_user_long_term_preferences(str(user_id), store=active_store)
    episodic = get_user_episodic_events(str(user_id), limit=4, store=active_store)

    lines: List[str] = []

    # Merge target roles
    roles = list(dict.fromkeys((domain_info.get("profile_roles") or []) + (prefs.get("target_roles") or [])))
    if roles:
        lines.append(f"- Vị trí mục tiêu (Target Roles): {', '.join(roles)}")

    # Background profile skills (kept separate from explicit LTM preferred_skills)
    profile_skills = domain_info.get("profile_skills") or []
    if profile_skills:
        lines.append(f"- Kỹ năng cốt lõi (Hồ sơ): {', '.join(profile_skills[:12])}")

    # Locations, Workplace type & explicit LTM Preferred Skills
    locs = prefs.get("preferred_locations") or []
    wp_type = prefs.get("workplace_type")
    pref_skills = prefs.get("preferred_skills") or []
    loc_parts = []
    if locs:
        loc_parts.append(f"Địa điểm: {', '.join(locs)}")
    if wp_type:
        loc_parts.append(f"Hình thức: {wp_type}")
    if pref_skills:
        loc_parts.append(f"Kỹ năng ưu tiên: {', '.join(pref_skills)}")
    if loc_parts:
        lines.append(f"- Sở thích làm việc: {' | '.join(loc_parts)}")

    # Min salary (USD or VND)
    min_sal = prefs.get("min_salary")
    if min_sal:
        currency = str(prefs.get("min_salary_currency") or "").upper()
        if currency == "USD" or (not currency and min_sal < 100_000):
            lines.append(f"- Mức lương kỳ vọng tối thiểu: >= ${min_sal:,} USD")
        else:
            sal_m = min_sal // 1_000_000 if min_sal >= 1_000_000 else min_sal
            lines.append(f"- Mức lương kỳ vọng tối thiểu: >= {sal_m} triệu VND")

    # Career notes
    notes = prefs.get("career_notes") or []
    if notes:
        lines.append(f"- Ghi chú sở thích: {'; '.join(notes)}")

    # Saved jobs from DB
    saved_jobs = domain_info.get("saved_jobs") or []
    if saved_jobs:
        lines.append(f"- Việc làm đã lưu: {', '.join(saved_jobs)}")

    # Episodic history
    if episodic:
        ep_strs = [e.get("summary", "") for e in episodic if e.get("summary")]
        if ep_strs:
            lines.append(f"- Lịch sử tương tác gần đây: {'; '.join(ep_strs)}")

    block = "\n".join(lines)
    with _LTM_CACHE_LOCK:
        _LTM_BLOCK_CACHE[cache_key] = (now + LTM_CACHE_TTL_SECONDS, block)
    return block


def build_compact_supervisor_memory_block(
    user_id: Optional[str],
    store: Optional[PersistentLongTermStore] = None,
) -> str:
    """
    Build an ultra-compact LTM routing summary (<= 3 lines) for `supervisor`:
    retains profile presence, saved-job count, and high-level work preferences
    while omitting the full skill array, saved-job UUIDs, and episodic logs.
    """
    if not user_id:
        return ""

    active_store = store or long_term_store
    domain_info = _fetch_domain_profile_and_saved_summary(str(user_id))
    prefs = get_user_long_term_preferences(str(user_id), store=active_store)

    lines: List[str] = []
    profile_skills = domain_info.get("profile_skills") or []
    profile_roles = domain_info.get("profile_roles") or []
    profile_summary = (domain_info.get("profile_summary") or "").strip()
    if profile_skills or profile_roles or profile_summary:
        role_text = ", ".join(profile_roles[:2]) or "chưa đặt"
        lines.append(f"- Hồ sơ: có ({len(profile_skills)} kỹ năng, vai trò: {role_text})")
    else:
        lines.append("- Hồ sơ: trống")

    saved_jobs = domain_info.get("saved_jobs") or []
    if saved_jobs:
        lines.append(f"- Việc làm đã lưu: {len(saved_jobs)} mục")

    pref_parts: List[str] = []
    if prefs.get("workplace_type"):
        pref_parts.append(f"workplace_type={prefs['workplace_type']}")
    if prefs.get("preferred_locations"):
        pref_parts.append(f"preferred_locations={', '.join(prefs['preferred_locations'][:3])}")
    if prefs.get("preferred_skills"):
        pref_parts.append(f"preferred_skills={', '.join(prefs['preferred_skills'][:4])}")
    if prefs.get("min_salary"):
        cur = str(prefs.get("min_salary_currency") or "").upper()
        if cur == "USD" or (not cur and int(prefs["min_salary"]) < 100_000):
            pref_parts.append(f"min_salary=${int(prefs['min_salary']):,} USD")
        else:
            pref_parts.append(f"min_salary={prefs['min_salary']}")
    if pref_parts:
        lines.append(f"- Sở thích làm việc: {' | '.join(pref_parts)}")

    return "\n".join(lines)


# =====================================================================
# TẦNG 2: SHORT-TERM SESSION MEMORY (Sliding Window & Summarization)
# =====================================================================

def is_dialogue_message(msg: BaseMessage) -> bool:
    """Check if message is part of user-facing dialogue (not internal worker raw data/tool dumps)."""
    if isinstance(msg, HumanMessage) or getattr(msg, "type", None) == "human":
        return True
    if isinstance(msg, AIMessage) or getattr(msg, "type", None) == "ai":
        name = getattr(msg, "name", None)
        # Only keep final responder messages or messages without internal worker names
        if name in {None, "", "responder"}:
            return True
    return False


def filter_dialogue_messages(messages: List[BaseMessage]) -> List[BaseMessage]:
    """Filter out internal worker tool calls/logs, preserving user-assistant dialogue flow."""
    return [m for m in messages if is_dialogue_message(m)]


def estimate_tokens(text: str) -> int:
    """Fast approximation of token count (~4 chars per token)."""
    if not text:
        return 0
    return max(1, len(str(text)) // 4 + 1)


def partition_messages_for_window(
    messages: List[BaseMessage],
    window_size: int = DEFAULT_WINDOW_SIZE,
) -> Tuple[List[BaseMessage], List[BaseMessage]]:
    """
    Split messages into:
    - old_messages: candidates outside window for summarization
    - recent_messages: kept intact in the sliding window
    """
    clean_messages = filter_dialogue_messages(messages)
    if len(clean_messages) <= window_size:
        return [], clean_messages

    old_messages = clean_messages[:-window_size]
    recent_messages = clean_messages[-window_size:]
    return old_messages, recent_messages


def summarize_conversation_turns(
    old_messages: List[BaseMessage],
    existing_summary: Optional[str] = None,
) -> str:
    """
    Incrementally summarize older messages into a concise summary.
    Includes deterministic fallback for test/offline environments.
    """
    if not old_messages:
        return existing_summary or ""

    lines = []
    for m in old_messages:
        role = "Người dùng" if (isinstance(m, HumanMessage) or getattr(m, "type", None) == "human") else "Trợ lý AI"
        content = m.content if isinstance(m.content, str) else str(m.content)
        # Truncate overly long single messages in summarization buffer
        if len(content) > 300:
            content = content[:300] + "..."
        lines.append(f"- {role}: {content}")

    dialogue_text = "\n".join(lines)

    # In testing or when LLM is not configured, use fast deterministic extractive summarization
    if not is_llm_configured() or not model:
        summary_points = []
        if existing_summary and existing_summary.strip():
            summary_points.append(existing_summary.strip())
        summary_points.append(f"Ngữ cảnh gần nhất: {dialogue_text[:350]}")
        return "\n".join(summary_points)

    prompt = f"""Bạn là bộ phận quản lý bộ nhớ (Short-term Session Memory) của AI Job Search Assistant.
Nhiệm vụ: Cập nhật bản tóm tắt ngắn gọn (3-5 câu gạch đầu dòng) về ngữ cảnh hội thoại của người dùng dựa trên thông tin cũ và các lượt đối thoại mới.

Bản tóm tắt trước đó (nếu có):
{existing_summary or "Chưa có"}

Các lượt đối thoại cũ cần tóm tắt nén lại:
{dialogue_text}

Yêu cầu tóm tắt:
- Giữ lại các tiêu chí tìm việc quan trọng (vị trí/chức danh, địa điểm, kỹ năng, lương, hình thức remote/onsite).
- Ghi nhận các công việc hoặc thao tác người dùng đã thực hiện (lưu job, so sánh, phân tích).
- Trả về dạng gạch đầu dòng súc tích, không chào hỏi, không dài dòng.
"""
    try:
        res = model.invoke([HumanMessage(content=prompt)])
        content = res.content if isinstance(res.content, str) else str(res.content)
        return content.strip()
    except Exception:
        # Fallback if LLM invocation fails
        base = existing_summary.strip() + "\n" if existing_summary else ""
        return f"{base}Các trao đổi trước:\n{dialogue_text[:300]}".strip()


def summarize_incremental_window(
    messages: List[BaseMessage],
    existing_summary: Optional[str] = None,
    summarized_count: int = 0,
    window_size: int = DEFAULT_WINDOW_SIZE,
    batch_size: int = SUMMARY_BATCH_SIZE,
) -> Tuple[str, int]:
    """
    Incrementally summarize ONLY newly evicted dialogue messages outside the sliding window.
    Waits until at least `batch_size` new messages accumulate beyond `summarized_count`
    to avoid redundant LLM calls on every turn.
    Returns (updated_summary, new_summarized_count).
    """
    old_messages, _ = partition_messages_for_window(messages, window_size=window_size)
    safe_count = max(0, min(summarized_count or 0, len(old_messages)))
    delta = old_messages[safe_count:]
    if len(delta) < batch_size:
        return existing_summary or "", safe_count

    updated = summarize_conversation_turns(delta, existing_summary=existing_summary)
    return updated, len(old_messages)


def build_memory_context_messages(
    system_prompt: str,
    messages: List[BaseMessage],
    session_summary: Optional[str] = None,
    window_size: int = DEFAULT_WINDOW_SIZE,
    token_budget: int = MAX_TOKEN_BUDGET,
    include_worker_results_in_current_turn: bool = True,
    user_id: Optional[str] = None,
    store: Optional[PersistentLongTermStore] = None,
    compact_ltm: bool = False,
) -> List[BaseMessage]:
    """
    Construct the optimized context messages for LLM invocation:
    1. System prompt enhanced with:
       - [HỒ SƠ & BỘ NHỚ DÀI HẠN CỦA NGƯỜI DÙNG (LONG-TERM MEMORY)] (Tầng 3, if user_id has data)
       - [TÓM TẮT NGỮ CẢNH HỘI THOẠI TRƯỚC ĐÓ (SHORT-TERM SESSION MEMORY)] (Tầng 2, if summary exists)
    2. Sliding window of recent dialogue messages.
    3. Respects token budget and ensures proper formatting.
    """
    # Evict and window
    _, recent_dialogue = partition_messages_for_window(messages, window_size=window_size)

    # Build enriched system prompt
    system_content_parts = [system_prompt.strip()]

    # Inject Tầng 3: Long-Term Persistent Memory
    if user_id:
        ltm_block = (
            build_compact_supervisor_memory_block(user_id, store=store)
            if compact_ltm
            else build_long_term_memory_block(user_id, store=store)
        )
        if ltm_block and ltm_block.strip():
            system_content_parts.append(
                f"[HỒ SƠ & BỘ NHỚ DÀI HẠN CỦA NGƯỜI DÙNG (LONG-TERM MEMORY)]:\n{ltm_block.strip()}"
            )

    # Inject Tầng 2: Short-Term Session Summary
    if session_summary and session_summary.strip():
        system_content_parts.append(
            f"[TÓM TẮT NGỮ CẢNH HỘI THOẠI TRƯỚC ĐÓ (SHORT-TERM SESSION MEMORY)]:\n{session_summary.strip()}"
        )

    enriched_system_msg = SystemMessage(content="\n\n".join(system_content_parts))

    # Add recent messages while respecting token budget
    total_tokens = estimate_tokens(enriched_system_msg.content)
    selected_msgs: List[BaseMessage] = []

    for msg in reversed(recent_dialogue):
        msg_tokens = estimate_tokens(str(msg.content))
        if total_tokens + msg_tokens > token_budget and selected_msgs:
            break
        selected_msgs.insert(0, msg)
        total_tokens += msg_tokens

    # If current turn has worker messages that need to be seen by the current node (e.g. supervisor routing after worker)
    if include_worker_results_in_current_turn and messages:
        last_msg = messages[-1]
        if not is_dialogue_message(last_msg) and (not selected_msgs or selected_msgs[-1] != last_msg):
            selected_msgs.append(last_msg)

    return [enriched_system_msg] + selected_msgs
