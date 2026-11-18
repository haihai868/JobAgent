import json
import os
import re
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, Field
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.integrations.llm import is_llm_configured, model as default_llm_model
from app.models.taxonomy import TaxonomyAlias, TaxonomyRole, TaxonomySkill

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SKILLS_SEED_PATH = DATA_DIR / "lightcast_open_skills_seed.json"
ROLES_SEED_PATH = DATA_DIR / "modern_it_roles_seed.json"

STANDARD_CATEGORY_TITLES: Dict[str, str] = {
    "programming_languages": "Programming Languages",
    "backend_frameworks": "Backend & API Frameworks",
    "frontend_frameworks": "Frontend & Web UI Frameworks",
    "mobile_development": "Mobile Application Development",
    "relational_databases": "Relational Database Management Systems",
    "nosql_key_value_databases": "NoSQL, Document & Caching Databases",
    "vector_databases": "Vector Databases & Semantic Search",
    "cloud_platforms": "Cloud Computing Platforms",
    "containers_orchestration": "Containerization & Orchestration",
    "ci_cd_devops": "CI/CD, IaC & DevOps Automation",
    "messaging_streaming": "Message Brokers & Event Streaming",
    "ai_ml_dl_core": "Machine Learning & Deep Learning Core",
    "llm_genai_agentic": "Large Language Models, RAG & Agentic AI",
    "mlops_data_engineering": "MLOps, LLMOps & Data Pipelines",
    "testing_qa_security": "Software Testing, Architecture & Security",
    "soft_leadership_skills": "Professional, Agile & Leadership Skills",
}

# Categories where specific tools share transferable architecture concepts (Tier-3 Sibling weight = 0.70)
INTERCHANGEABLE_SIBLING_CATEGORIES: Set[str] = {
    "relational_databases",
    "nosql_key_value_databases",
    "vector_databases",
    "cloud_platforms",
    "containers_orchestration",
    "ci_cd_devops",
    "messaging_streaming",
    "backend_frameworks",
    "frontend_frameworks",
    "testing_qa_security",
    "mlops_data_engineering",
}


def clean_lookup_key(raw: str) -> str:
    """
    Normalize raw skill or role text into a lookup key while preserving special tech symbols
    such as c++, c#, f#, and .net, and stripping trailing version numbers like 'React.js 18'.
    """
    if not raw:
        return ""
    s = str(raw).lower().strip()
    s = (
        s.replace("c++", "cplusplus")
        .replace("c#", "csharp")
        .replace("f#", "fsharp")
        .replace(".net", "dotnet")
    )
    # Strip trailing version tokens separated by space (e.g., "React.js 18" -> "react.js", "LangGraph 0.3" -> "langgraph")
    s = re.sub(r"\s+v?\d+(\.\d+)*$", "", s)
    # Replace separators with single space
    s = re.sub(r"[\.\-\_\/]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def slugify_canonical(raw: str) -> str:
    """Convert any skill/category string into a canonical snake_case identifier."""
    key = clean_lookup_key(raw)
    slug = re.sub(r"[^a-z0-9]+", "_", key).strip("_")
    return slug or "unknown_skill"


@dataclass(frozen=True)
class TaxonomySkillDTO:
    id: str
    canonical_name: str
    display_name: str
    taxonomy_id: Optional[str]
    skill_type: str
    category_id: str
    category_title: str
    category: str  # 'technical' | 'soft'
    is_umbrella: bool
    is_hot_tech: bool
    source: str


@dataclass(frozen=True)
class TaxonomyRoleDTO:
    role_id: str
    title: str
    domain: str
    alternate_titles: Tuple[str, ...] = field(default_factory=tuple)
    core_category_ids: Tuple[str, ...] = field(default_factory=tuple)
    source: str = "COMMUNITY"


@dataclass(frozen=True)
class SkillMatchResult:
    jd_skill: str
    jd_canonical: str
    match_tier: Literal["exact", "umbrella", "sibling", "missing"]
    weight: float
    matched_user_skill: Optional[str] = None
    category_id: Optional[str] = None
    category_title: Optional[str] = None
    is_hot_tech: bool = False


@dataclass(frozen=True)
class ParsedSearchCriteria:
    resolved_role_id: Optional[str]
    inferred_canonical_skills: List[str]
    explicit_canonical_skills: List[str]
    all_canonical_skills: List[str]
    residual_keywords: List[str]


class DiscoveredSkillClassification(BaseModel):
    raw_name: str = Field(..., description="Original skill name")
    canonical_name: str = Field(..., description="Normalized snake_case identifier")
    display_name: str = Field(..., description="Clean human-readable display name")
    category_id: str = Field(..., description="One of the standard category_ids")
    category: Literal["technical", "soft"] = "technical"
    is_hot_tech: bool = False


class BatchDiscoveredSkills(BaseModel):
    items: List[DiscoveredSkillClassification] = Field(default_factory=list)


class TaxonomyService:
    """
    Centralized Open AI/IT Taxonomy Service backed by an O(1) In-Memory Cache
    and persistent storage (`taxonomy_skills`, `taxonomy_aliases`, `taxonomy_roles`).
    Supports:
      - Offline-first Lightcast Open Skills Free seed + Modern IT/AI Roles
      - O(1) alias & variant lookup
      - Thread-safe On-the-fly Self-Learning (`source='AI_EXTRACTED'`)
      - Search query pre-parsing for Single-SQL execution
      - 3-Tier Hierarchical Taxonomy Matching (Exact 1.0, Umbrella 0.95, Sibling 0.70)
    """

    _lock = threading.RLock()
    _cache_loaded: bool = False
    _initialized_binds: Set[str] = set()

    _alias_to_canonical: Dict[str, str] = {}
    _skills_by_canonical: Dict[str, TaxonomySkillDTO] = {}
    _skills_by_category: Dict[str, Set[str]] = {}
    _umbrella_by_category: Dict[str, str] = {}

    _role_alias_to_id: Dict[str, str] = {}
    _roles_by_id: Dict[str, TaxonomyRoleDTO] = {}

    @classmethod
    def reset_cache(cls) -> None:
        """Clear in-memory cache and initialized bind registry (useful for tests)."""
        with cls._lock:
            cls._cache_loaded = False
            cls._initialized_binds.clear()
            cls._alias_to_canonical.clear()
            cls._skills_by_canonical.clear()
            cls._skills_by_category.clear()
            cls._umbrella_by_category.clear()
            cls._role_alias_to_id.clear()
            cls._roles_by_id.clear()

    @classmethod
    def _register_skill_dto_in_ram(cls, dto: TaxonomySkillDTO, aliases: List[str]) -> None:
        cls._skills_by_canonical[dto.canonical_name] = dto
        if dto.category_id:
            cls._skills_by_category.setdefault(dto.category_id, set()).add(dto.canonical_name)
            if dto.is_umbrella:
                cls._umbrella_by_category[dto.category_id] = dto.canonical_name

        # Index canonical, display, and explicit aliases (both spaced and compact forms)
        candidate_forms = [dto.canonical_name, dto.canonical_name.replace("_", " "), dto.display_name] + list(aliases)
        for form in candidate_forms:
            k = clean_lookup_key(form)
            if k:
                cls._alias_to_canonical.setdefault(k, dto.canonical_name)
                compact = k.replace(" ", "")
                if compact:
                    cls._alias_to_canonical.setdefault(compact, dto.canonical_name)

    @classmethod
    def _register_role_dto_in_ram(cls, dto: TaxonomyRoleDTO) -> None:
        cls._roles_by_id[dto.role_id] = dto
        forms = [dto.role_id.replace("_", " "), dto.title] + list(dto.alternate_titles)
        for form in forms:
            k = clean_lookup_key(form)
            if k:
                cls._role_alias_to_id.setdefault(k, dto.role_id)
                compact = k.replace(" ", "")
                if compact:
                    cls._role_alias_to_id.setdefault(compact, dto.role_id)

    @classmethod
    def _load_seed_files(cls) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        skills_data: List[Dict[str, Any]] = []
        roles_data: List[Dict[str, Any]] = []
        if SKILLS_SEED_PATH.exists():
            with open(SKILLS_SEED_PATH, "r", encoding="utf-8") as f:
                skills_data = json.load(f)
        if ROLES_SEED_PATH.exists():
            with open(ROLES_SEED_PATH, "r", encoding="utf-8") as f:
                roles_data = json.load(f)
        return skills_data, roles_data

    @classmethod
    def _ensure_memory_seed_only(cls) -> None:
        """Populate RAM cache directly from seed JSON files when no DB session is supplied."""
        with cls._lock:
            if cls._cache_loaded:
                return
            skills_data, roles_data = cls._load_seed_files()
            for item in skills_data:
                dto = TaxonomySkillDTO(
                    id=str(uuid.uuid5(uuid.NAMESPACE_DNS, item["canonical_name"])),
                    canonical_name=item["canonical_name"],
                    display_name=item["display_name"],
                    taxonomy_id=item.get("taxonomy_id"),
                    skill_type=item.get("skill_type", "ST1"),
                    category_id=item.get("category_id", "backend_frameworks"),
                    category_title=item.get("category_title", "Backend & API Frameworks"),
                    category=item.get("category", "technical"),
                    is_umbrella=bool(item.get("is_umbrella", False)),
                    is_hot_tech=bool(item.get("is_hot_tech", False)),
                    source=item.get("source", "LIGHTCAST_OPEN"),
                )
                cls._register_skill_dto_in_ram(dto, item.get("aliases", []))

            for r in roles_data:
                role_dto = TaxonomyRoleDTO(
                    role_id=r["role_id"],
                    title=r["title"],
                    domain=r["domain"],
                    alternate_titles=tuple(r.get("alternate_titles", [])),
                    core_category_ids=tuple(r.get("core_category_ids", [])),
                    source=r.get("source", "COMMUNITY"),
                )
                cls._register_role_dto_in_ram(role_dto)

            cls._cache_loaded = True

    @classmethod
    def ensure_initialized(cls, db: Optional[Session] = None, force_reload: bool = False) -> None:
        """
        Ensure DB schema (`taxonomy_*` tables and new `jobs` columns) exists, seed initial
        Lightcast Open Skills & Modern IT Roles if empty, and populate O(1) RAM Hash Maps.
        Executes 0 SQL queries once initialized for the active database bind.
        """
        if db is None:
            cls._ensure_memory_seed_only()
            return

        bind = db.get_bind()
        bind_key = f"{id(bind)}:{getattr(bind, 'url', 'default')}"

        if not force_reload and cls._cache_loaded and bind_key in cls._initialized_binds:
            return

        with cls._lock:
            if not force_reload and cls._cache_loaded and bind_key in cls._initialized_binds:
                return

            # 1. Ensure tables exist
            for model_cls in (TaxonomySkill, TaxonomyAlias, TaxonomyRole):
                model_cls.__table__.create(bind=bind, checkfirst=True)

            # 2. Safe auto-migration for existing `jobs` table missing new columns
            inspector = inspect(bind)
            if inspector.has_table("jobs"):
                existing_cols = {col["name"] for col in inspector.get_columns("jobs")}
                altered = False
                if "role_id" not in existing_cols:
                    db.execute(text("ALTER TABLE jobs ADD COLUMN role_id VARCHAR(100)"))
                    altered = True
                if "canonical_skills" not in existing_cols:
                    if bind.dialect.name == "postgresql":
                        db.execute(text("ALTER TABLE jobs ADD COLUMN canonical_skills JSONB DEFAULT '[]'::jsonb NOT NULL"))
                    else:
                        db.execute(text("ALTER TABLE jobs ADD COLUMN canonical_skills JSON DEFAULT '[]' NOT NULL"))
                    altered = True
                if altered:
                    db.commit()

            # 3. Seed database if taxonomy tables are empty
            skills_data, roles_data = cls._load_seed_files()
            if db.query(TaxonomySkill.id).first() is None:
                seen_aliases: Set[str] = set()
                for item in skills_data:
                    skill_row = TaxonomySkill(
                        canonical_name=item["canonical_name"],
                        display_name=item["display_name"],
                        taxonomy_id=item.get("taxonomy_id"),
                        skill_type=item.get("skill_type", "ST1"),
                        category_id=item.get("category_id"),
                        category_title=item.get("category_title"),
                        category=item.get("category", "technical"),
                        is_umbrella=bool(item.get("is_umbrella", False)),
                        is_hot_tech=bool(item.get("is_hot_tech", False)),
                        source=item.get("source", "LIGHTCAST_OPEN"),
                    )
                    db.add(skill_row)
                    db.flush()

                    raw_aliases = list(item.get("aliases", [])) + [item["canonical_name"], item["display_name"]]
                    for raw_a in raw_aliases:
                        for key_form in (clean_lookup_key(raw_a), clean_lookup_key(raw_a).replace(" ", "")):
                            if key_form and key_form not in seen_aliases:
                                seen_aliases.add(key_form)
                                db.add(TaxonomyAlias(alias_name=key_form, raw_alias=raw_a, skill_id=skill_row.id))

                db.commit()

            if db.query(TaxonomyRole.role_id).first() is None:
                for r in roles_data:
                    db.add(
                        TaxonomyRole(
                            role_id=r["role_id"],
                            title=r["title"],
                            domain=r["domain"],
                            alternate_titles=r.get("alternate_titles", []),
                            core_category_ids=r.get("core_category_ids", []),
                            source=r.get("source", "COMMUNITY"),
                        )
                    )
                db.commit()

            # 4. Load entire DB taxonomy into O(1) RAM Hash Maps
            cls._alias_to_canonical.clear()
            cls._skills_by_canonical.clear()
            cls._skills_by_category.clear()
            cls._umbrella_by_category.clear()
            cls._role_alias_to_id.clear()
            cls._roles_by_id.clear()

            all_skills = db.query(TaxonomySkill).all()
            aliases_by_skill_id: Dict[Any, List[str]] = {}
            for a in db.query(TaxonomyAlias).all():
                aliases_by_skill_id.setdefault(a.skill_id, []).append(a.alias_name)

            for row in all_skills:
                dto = TaxonomySkillDTO(
                    id=str(row.id),
                    canonical_name=row.canonical_name,
                    display_name=row.display_name,
                    taxonomy_id=row.taxonomy_id,
                    skill_type=row.skill_type,
                    category_id=row.category_id or "backend_frameworks",
                    category_title=row.category_title or STANDARD_CATEGORY_TITLES.get(row.category_id or "", "Software Engineering"),
                    category=row.category,
                    is_umbrella=bool(row.is_umbrella),
                    is_hot_tech=bool(row.is_hot_tech),
                    source=row.source,
                )
                cls._register_skill_dto_in_ram(dto, aliases_by_skill_id.get(row.id, []))

            for r_row in db.query(TaxonomyRole).all():
                role_dto = TaxonomyRoleDTO(
                    role_id=r_row.role_id,
                    title=r_row.title,
                    domain=r_row.domain,
                    alternate_titles=tuple(r_row.alternate_titles or []),
                    core_category_ids=tuple(r_row.core_category_ids or []),
                    source=r_row.source,
                )
                cls._register_role_dto_in_ram(role_dto)

            cls._initialized_binds.add(bind_key)
            cls._cache_loaded = True

    @classmethod
    def _lookup_in_ram(cls, raw_name: str) -> Optional[TaxonomySkillDTO]:
        key = clean_lookup_key(raw_name)
        if not key:
            return None
        canonical = cls._alias_to_canonical.get(key) or cls._alias_to_canonical.get(key.replace(" ", ""))
        if canonical:
            return cls._skills_by_canonical.get(canonical)
        return None

    @classmethod
    def _heuristic_classify_unknown_skill(cls, raw_name: str) -> DiscoveredSkillClassification:
        """Deterministic heuristic classifier for unknown skills when offline or in tests."""
        low = raw_name.lower().strip()
        canonical = slugify_canonical(raw_name)
        category_id = "backend_frameworks"
        category: Literal["technical", "soft"] = "technical"
        is_hot_tech = True

        if any(kw in low for kw in ["llm", "gpt", "deepseek", "qwen", "claude", "mistral", "groq", "rag", "agent", "llama", "gemini", "mcp", "autogen", "crewai"]):
            category_id = "llm_genai_agentic"
        elif any(kw in low for kw in ["vector", "lancedb", "marqo"]):
            category_id = "vector_databases"
        elif any(kw in low for kw in ["sql", "cockroach", "tidb", "clickhouse", "snowflake"]):
            category_id = "relational_databases"
        elif any(kw in low for kw in ["astro", "svelte", "solid", "remix", "nuxt", "htmx", "vite", "js", "css", "ui"]):
            category_id = "frontend_frameworks"
        elif any(kw in low for kw in ["docker", "kube", "podman", "rancher"]):
            category_id = "containers_orchestration"
        elif any(kw in low for kw in ["airflow", "dagster", "prefect", "mlops", "ray", "modal"]):
            category_id = "mlops_data_engineering"
        elif any(kw in low for kw in ["cloud", "vercel", "netlify", "fly.io", "supabase"]):
            category_id = "cloud_platforms"
        elif any(kw in low for kw in ["leadership", "mentoring", "presentation", "negotiation", "time management"]):
            category_id = "soft_leadership_skills"
            category = "soft"
            is_hot_tech = False

        return DiscoveredSkillClassification(
            raw_name=raw_name,
            canonical_name=canonical,
            display_name=raw_name.strip(),
            category_id=category_id,
            category=category,
            is_hot_tech=is_hot_tech,
        )

    @classmethod
    def _learn_unknown_skills_batch(
        cls,
        db: Optional[Session],
        unknown_names: List[str],
        llm_provider: Any = None,
    ) -> List[TaxonomySkillDTO]:
        """
        On-the-fly Self-Learning pipeline (`source='AI_EXTRACTED'`).
        Classifies unknown terms via Batch LLM (if active) or Heuristic fallback,
        persists idempotently to DB, and hot-updates In-Memory RAM Cache under RLock.
        """
        if not unknown_names:
            return []

        classifications: List[DiscoveredSkillClassification] = []
        active_llm = llm_provider if llm_provider is not None else (default_llm_model if is_llm_configured() else None)

        if active_llm is not None and hasattr(active_llm, "with_structured_output"):
            try:
                cat_list = ", ".join(STANDARD_CATEGORY_TITLES.keys())
                prompt = (
                    "Classify the following newly encountered IT/AI skills into the Open AI/IT Taxonomy.\n"
                    f"Available category_id values: [{cat_list}].\n"
                    "Return structured classifications with clean snake_case canonical_name (without version numbers), "
                    "human-friendly display_name, category_id, category ('technical' or 'soft'), and is_hot_tech.\n\n"
                    f"Skills: {json.dumps(unknown_names, ensure_ascii=False)}"
                )
                structured = active_llm.with_structured_output(BatchDiscoveredSkills)
                res = structured.invoke(prompt)
                if res and getattr(res, "items", None):
                    classifications = list(res.items)
            except Exception:
                classifications = []

        # Ensure every unknown name has a classification
        classified_map = {c.raw_name.lower().strip(): c for c in classifications}
        final_classifications: List[DiscoveredSkillClassification] = []
        for raw in unknown_names:
            c = classified_map.get(raw.lower().strip())
            if c is None:
                c = cls._heuristic_classify_unknown_skill(raw)
            if c.category_id not in STANDARD_CATEGORY_TITLES:
                c.category_id = "backend_frameworks"
            final_classifications.append(c)

        learned_dtos: List[TaxonomySkillDTO] = []
        with cls._lock:
            for item in final_classifications:
                canonical = slugify_canonical(item.canonical_name or item.raw_name)
                cat_title = STANDARD_CATEGORY_TITLES.get(item.category_id, "Backend & API Frameworks")

                # Re-check in case another concurrent request just added it
                existing_dto = cls._lookup_in_ram(item.raw_name) or cls._skills_by_canonical.get(canonical)
                if existing_dto:
                    learned_dtos.append(existing_dto)
                    continue

                skill_id_str = str(uuid.uuid4())
                if db is not None:
                    db_skill = db.query(TaxonomySkill).filter(TaxonomySkill.canonical_name == canonical).first()
                    if not db_skill:
                        db_skill = TaxonomySkill(
                            canonical_name=canonical,
                            display_name=item.display_name or item.raw_name.strip(),
                            taxonomy_id=None,
                            skill_type="ST2" if item.category == "soft" else "ST1",
                            category_id=item.category_id,
                            category_title=cat_title,
                            category=item.category,
                            is_umbrella=False,
                            is_hot_tech=bool(item.is_hot_tech),
                            source="AI_EXTRACTED",
                        )
                        db.add(db_skill)
                        db.flush()

                    skill_id_str = str(db_skill.id)
                    # Register aliases idempotently in DB
                    alias_candidates = [
                        clean_lookup_key(item.raw_name),
                        clean_lookup_key(item.raw_name).replace(" ", ""),
                        clean_lookup_key(canonical),
                    ]
                    for ak in dict.fromkeys(k for k in alias_candidates if k):
                        if not db.query(TaxonomyAlias).filter(TaxonomyAlias.alias_name == ak).first():
                            db.add(TaxonomyAlias(alias_name=ak, raw_alias=item.raw_name, skill_id=db_skill.id))

                    dto = TaxonomySkillDTO(
                        id=skill_id_str,
                        canonical_name=db_skill.canonical_name,
                        display_name=db_skill.display_name,
                        taxonomy_id=db_skill.taxonomy_id,
                        skill_type=db_skill.skill_type,
                        category_id=db_skill.category_id or item.category_id,
                        category_title=db_skill.category_title or cat_title,
                        category=db_skill.category,
                        is_umbrella=bool(db_skill.is_umbrella),
                        is_hot_tech=bool(db_skill.is_hot_tech),
                        source=db_skill.source,
                    )
                else:
                    dto = TaxonomySkillDTO(
                        id=skill_id_str,
                        canonical_name=canonical,
                        display_name=item.display_name or item.raw_name.strip(),
                        taxonomy_id=None,
                        skill_type="ST2" if item.category == "soft" else "ST1",
                        category_id=item.category_id,
                        category_title=cat_title,
                        category=item.category,
                        is_umbrella=False,
                        is_hot_tech=bool(item.is_hot_tech),
                        source="AI_EXTRACTED",
                    )

                cls._register_skill_dto_in_ram(dto, [item.raw_name])
                learned_dtos.append(dto)

            if db is not None:
                db.commit()

        return learned_dtos

    @classmethod
    def resolve_skill(
        cls,
        raw_name: str,
        db: Optional[Session] = None,
        allow_ai_learning: bool = False,
        llm_provider: Any = None,
    ) -> TaxonomySkillDTO:
        """
        Resolve any raw skill string to a canonical TaxonomySkillDTO in O(1) via RAM Cache.
        If unknown and allow_ai_learning=True, triggers On-the-fly Self-Learning (AI_EXTRACTED).
        """
        cls.ensure_initialized(db)
        if not raw_name or not str(raw_name).strip():
            return TaxonomySkillDTO(
                id="",
                canonical_name="",
                display_name="",
                taxonomy_id=None,
                skill_type="ST1",
                category_id="backend_frameworks",
                category_title="Backend & API Frameworks",
                category="technical",
                is_umbrella=False,
                is_hot_tech=False,
                source="COMMUNITY",
            )

        dto = cls._lookup_in_ram(raw_name)
        if dto is not None:
            return dto

        if allow_ai_learning:
            learned = cls._learn_unknown_skills_batch(db, [str(raw_name).strip()], llm_provider=llm_provider)
            if learned:
                return learned[0]

        fallback_canonical = slugify_canonical(raw_name)
        return TaxonomySkillDTO(
            id="",
            canonical_name=fallback_canonical,
            display_name=str(raw_name).strip(),
            taxonomy_id=None,
            skill_type="ST1",
            category_id="backend_frameworks",
            category_title="Backend & API Frameworks",
            category="technical",
            is_umbrella=False,
            is_hot_tech=False,
            source="COMMUNITY",
        )

    @classmethod
    def normalize_skill_items(
        cls,
        db: Optional[Session],
        raw_skills: List[Any],
        allow_ai_learning: bool = True,
        llm_provider: Any = None,
    ) -> List[Dict[str, Any]]:
        """
        Enrich a list of strings/dicts/SkillItems with canonical taxonomy metadata while
        preserving original `name`, `level`, and `years`.
        """
        cls.ensure_initialized(db)
        if not raw_skills:
            return []

        # Pre-discover unknown terms in a single batch if allow_ai_learning=True
        if allow_ai_learning:
            unknown_names: List[str] = []
            seen_unknown: Set[str] = set()
            for item in raw_skills:
                raw_name = item.get("name", "") if isinstance(item, dict) else (getattr(item, "name", None) or str(item))
                raw_name = str(raw_name).strip()
                if raw_name and cls._lookup_in_ram(raw_name) is None:
                    k = clean_lookup_key(raw_name)
                    if k not in seen_unknown:
                        seen_unknown.add(k)
                        unknown_names.append(raw_name)
            if unknown_names:
                cls._learn_unknown_skills_batch(db, unknown_names, llm_provider=llm_provider)

        enriched: List[Dict[str, Any]] = []
        for item in raw_skills:
            if isinstance(item, dict):
                item_dict = dict(item)
                raw_name = str(item_dict.get("name", "")).strip()
            elif hasattr(item, "model_dump"):
                item_dict = item.model_dump()
                raw_name = str(item_dict.get("name", "")).strip()
            else:
                raw_name = str(item).strip()
                item_dict = {"name": raw_name, "category": "technical", "level": None}

            if not raw_name:
                continue

            dto = cls.resolve_skill(raw_name, db=db, allow_ai_learning=False)
            item_dict["name"] = raw_name  # Preserve user's display name
            item_dict["canonical_name"] = dto.canonical_name
            item_dict["taxonomy_id"] = dto.taxonomy_id
            item_dict["category_id"] = dto.category_id
            item_dict["category_title"] = dto.category_title
            item_dict["is_hot_tech"] = dto.is_hot_tech
            if not item_dict.get("category"):
                item_dict["category"] = dto.category
            item_dict["source"] = dto.source
            enriched.append(item_dict)

        return enriched

    @classmethod
    def resolve_role(cls, raw_title: str, db: Optional[Session] = None) -> Optional[TaxonomyRoleDTO]:
        """Resolve a job title / target role to a normalized TaxonomyRoleDTO."""
        cls.ensure_initialized(db)
        if not raw_title or not raw_title.strip():
            return None

        key = clean_lookup_key(raw_title)
        if not key:
            return None

        role_id = cls._role_alias_to_id.get(key) or cls._role_alias_to_id.get(key.replace(" ", ""))
        if role_id:
            return cls._roles_by_id.get(role_id)

        # Substring / phrase match against known role aliases (longest match wins)
        best_role_id: Optional[str] = None
        best_len = 0
        padded_key = f" {key} "
        for alias, rid in cls._role_alias_to_id.items():
            if len(alias) >= 2 and (f" {alias} " in padded_key or alias == key):
                if len(alias) > best_len:
                    best_len = len(alias)
                    best_role_id = rid

        if best_role_id:
            return cls._roles_by_id.get(best_role_id)
        return None

    @classmethod
    def compute_job_taxonomy_fields(
        cls,
        db: Optional[Session],
        title: str,
        required_skills: Optional[List[str]],
        preferred_skills: Optional[List[str]],
    ) -> Tuple[Optional[str], List[str]]:
        """Compute pre-normalized `role_id` and `canonical_skills` array for a Job record."""
        cls.ensure_initialized(db)
        role_dto = cls.resolve_role(title, db=db)
        role_id = role_dto.role_id if role_dto else None

        combined = list(required_skills or []) + list(preferred_skills or [])
        canonical_list: List[str] = []
        seen: Set[str] = set()
        for raw_s in combined:
            dto = cls.resolve_skill(str(raw_s), db=db, allow_ai_learning=False)
            if dto.canonical_name and dto.canonical_name not in seen:
                seen.add(dto.canonical_name)
                canonical_list.append(dto.canonical_name)

        return role_id, canonical_list

    @classmethod
    def parse_search_criteria(
        cls,
        db: Optional[Session],
        target_role: Optional[str] = None,
        raw_skills: Optional[List[str]] = None,
    ) -> ParsedSearchCriteria:
        """
        Pre-parse natural language job search query (`target_role`) and `raw_skills`
        using the O(1) In-Memory Taxonomy Cache prior to Single-SQL execution.
        """
        cls.ensure_initialized(db)

        explicit_canonical: List[str] = []
        seen_explicit: Set[str] = set()
        for s in (raw_skills or []):
            dto = cls.resolve_skill(str(s), db=db, allow_ai_learning=False)
            if dto.canonical_name and dto.canonical_name not in seen_explicit:
                seen_explicit.add(dto.canonical_name)
                explicit_canonical.append(dto.canonical_name)

        resolved_role_id: Optional[str] = None
        inferred_canonical: List[str] = []
        seen_inferred: Set[str] = set()
        residual_keywords: List[str] = []

        if target_role and target_role.strip():
            role_dto = cls.resolve_role(target_role, db=db)
            if role_dto:
                resolved_role_id = role_dto.role_id

            # Scan n-grams (up to 3 words) and single tokens in target_role for embedded skills
            cleaned = clean_lookup_key(target_role)
            tokens = cleaned.split()
            matched_indices: Set[int] = set()

            # Check multi-word phrases first (3-gram, 2-gram) then 1-gram
            for n in (3, 2, 1):
                for i in range(len(tokens) - n + 1):
                    if any(idx in matched_indices for idx in range(i, i + n)):
                        continue
                    phrase = " ".join(tokens[i : i + n])
                    dto = cls._lookup_in_ram(phrase)
                    if dto is not None and not dto.is_umbrella:
                        if dto.canonical_name not in seen_inferred:
                            seen_inferred.add(dto.canonical_name)
                            inferred_canonical.append(dto.canonical_name)
                        for idx in range(i, i + n):
                            matched_indices.add(idx)

            for idx, tok in enumerate(tokens):
                if idx not in matched_indices:
                    residual_keywords.append(tok)

        all_canonical = list(dict.fromkeys(explicit_canonical + inferred_canonical))
        return ParsedSearchCriteria(
            resolved_role_id=resolved_role_id,
            inferred_canonical_skills=inferred_canonical,
            explicit_canonical_skills=explicit_canonical,
            all_canonical_skills=all_canonical,
            residual_keywords=residual_keywords,
        )

    @classmethod
    def build_user_skill_dtos(
        cls,
        raw_profile_skills: List[Any],
        db: Optional[Session] = None,
    ) -> Dict[str, TaxonomySkillDTO]:
        """Build a map of {canonical_name: TaxonomySkillDTO} from candidate profile skills."""
        cls.ensure_initialized(db)
        skill_map: Dict[str, TaxonomySkillDTO] = {}
        for item in raw_profile_skills or []:
            if isinstance(item, dict):
                raw_name = item.get("canonical_name") or item.get("name", "")
            elif hasattr(item, "name"):
                raw_name = getattr(item, "canonical_name", None) or getattr(item, "name", "")
            else:
                raw_name = str(item)
            if not raw_name:
                continue
            dto = cls.resolve_skill(str(raw_name), db=db, allow_ai_learning=False)
            if dto.canonical_name:
                skill_map[dto.canonical_name] = dto
        return skill_map

    @classmethod
    def match_skill_hierarchical(
        cls,
        jd_skill_raw: str,
        user_skill_dtos: Dict[str, TaxonomySkillDTO],
        db: Optional[Session] = None,
    ) -> SkillMatchResult:
        """
        3-Tier Hierarchical Taxonomy Matching:
          - Tier 1 (Exact Canonical Match): weight = 1.00
          - Tier 2 (Umbrella / Parent Category Match): weight = 0.95
          - Tier 3 (Sibling Tech Equivalence): weight = 0.70
          - Missing: weight = 0.00
        """
        cls.ensure_initialized(db)
        jd_dto = cls.resolve_skill(jd_skill_raw, db=db, allow_ai_learning=False)

        # Tier 1: Exact canonical match
        if jd_dto.canonical_name in user_skill_dtos:
            u_dto = user_skill_dtos[jd_dto.canonical_name]
            return SkillMatchResult(
                jd_skill=jd_skill_raw,
                jd_canonical=jd_dto.canonical_name,
                match_tier="exact",
                weight=1.0,
                matched_user_skill=u_dto.display_name,
                category_id=jd_dto.category_id,
                category_title=jd_dto.category_title,
                is_hot_tech=jd_dto.is_hot_tech,
            )

        # Tier 2: Umbrella / Parent Category Match (JD asks for parent concept like "Relational Database")
        if jd_dto.is_umbrella and jd_dto.category_id:
            for u_dto in user_skill_dtos.values():
                if u_dto.category_id == jd_dto.category_id:
                    return SkillMatchResult(
                        jd_skill=jd_skill_raw,
                        jd_canonical=jd_dto.canonical_name,
                        match_tier="umbrella",
                        weight=0.95,
                        matched_user_skill=u_dto.display_name,
                        category_id=jd_dto.category_id,
                        category_title=jd_dto.category_title,
                        is_hot_tech=jd_dto.is_hot_tech,
                    )

        # Tier 3: Sibling Tech Equivalence (JD asks for specific tool e.g. MySQL, candidate has PostgreSQL)
        if not jd_dto.is_umbrella and jd_dto.category_id in INTERCHANGEABLE_SIBLING_CATEGORIES:
            for u_dto in user_skill_dtos.values():
                if not u_dto.is_umbrella and u_dto.category_id == jd_dto.category_id:
                    return SkillMatchResult(
                        jd_skill=jd_skill_raw,
                        jd_canonical=jd_dto.canonical_name,
                        match_tier="sibling",
                        weight=0.70,
                        matched_user_skill=u_dto.display_name,
                        category_id=jd_dto.category_id,
                        category_title=jd_dto.category_title,
                        is_hot_tech=jd_dto.is_hot_tech,
                    )

        # No match
        return SkillMatchResult(
            jd_skill=jd_skill_raw,
            jd_canonical=jd_dto.canonical_name,
            match_tier="missing",
            weight=0.0,
            matched_user_skill=None,
            category_id=jd_dto.category_id,
            category_title=jd_dto.category_title,
            is_hot_tech=jd_dto.is_hot_tech,
        )

    @classmethod
    def scan_text_for_skills(cls, text_content: str, db: Optional[Session] = None) -> List[TaxonomySkillDTO]:
        """
        Scan job description / text against the In-Memory Open Taxonomy dictionary
        to surface concrete technical skills mentioned in prose.
        """
        cls.ensure_initialized(db)
        if not text_content or not text_content.strip():
            return []

        cleaned = clean_lookup_key(text_content)
        padded = f" {cleaned} "
        found: Dict[str, TaxonomySkillDTO] = {}

        # Match aliases with length >= 2 using boundary spaces to avoid substring false positives
        for alias, canonical in cls._alias_to_canonical.items():
            if len(alias) < 2 or canonical in found:
                continue
            # Avoid overly generic single words like 'cv', 'go', 'ui', 'tf' in free-form JD prose unless unambiguous
            if alias in {"cv", "go", "ui", "tf", "pg", "rtk", "drf"}:
                continue
            if f" {alias} " in padded:
                dto = cls._skills_by_canonical.get(canonical)
                if dto is not None and dto.category == "technical" and not dto.is_umbrella:
                    found[canonical] = dto

        # Sort hot_tech skills first
        return sorted(found.values(), key=lambda d: (not d.is_hot_tech, d.display_name))
