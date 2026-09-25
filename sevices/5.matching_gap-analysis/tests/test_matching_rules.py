from pathlib import Path

from app.core.config import Settings
from app.schemas import (
    CandidateProfile,
    CandidateSkill,
    CareerRequirements,
    RequiredSkill,
    SemanticMatch,
)
from app.services.bert_semantic_matcher import clamp_similarity
from app.services.gap_analysis import RuleBasedGapAnalysis
from app.services.matching_engine import RuleBasedMatchingEngine
from app.services.skill_normalizer import DefaultSkillNormalizer, PROFICIENCY_ORDER


def make_settings() -> Settings:
    return Settings(
        semantic_threshold=0.75,
        weight_exact=0.6,
        weight_semantic=0.4,
    )


def make_profile(*skills: CandidateSkill) -> CandidateProfile:
    return CandidateProfile(user_id="user-1", cv_analysis_id=1, skills=list(skills))


def make_requirements(*skills: RequiredSkill) -> CareerRequirements:
    return CareerRequirements(career_id="career-1", title="Backend", skills=list(skills))


def test_skill_normalization_aliases_and_highest_duplicate_proficiency() -> None:
    normalizer = DefaultSkillNormalizer()
    normalized = normalizer.normalize_candidate_skills(
        [
            CandidateSkill(name="ReactJS", proficiency="basic"),
            CandidateSkill(name="React", proficiency="advanced"),
            CandidateSkill(name="SpringBoot", proficiency="intermediate"),
            CandidateSkill(name="RESTful API", proficiency="basic"),
        ]
    )

    by_name = {skill.name: skill for skill in normalized}
    assert by_name["react"].proficiency == "advanced"
    assert set(by_name) == {"react", "spring boot", "rest api"}

    required = normalizer.normalize_required_skills(
        [
            RequiredSkill("1", "ReactJS", None, None, "essential"),
            RequiredSkill("2", "SpringBoot", None, None, "optional"),
            RequiredSkill("3", "RESTful API", None, None, "optional"),
        ]
    )
    assert [skill.name for skill in required] == ["react", "spring boot", "rest api"]


def test_proficiency_order_is_contract_order() -> None:
    assert PROFICIENCY_ORDER == {
        "none": 0,
        "basic": 1,
        "intermediate": 2,
        "advanced": 3,
    }


def test_exact_score_uses_total_required_skill_denominator() -> None:
    normalizer = DefaultSkillNormalizer()
    engine = RuleBasedMatchingEngine(normalizer, make_settings())
    profile = make_profile(CandidateSkill(name="React", proficiency="advanced"))
    requirements = make_requirements(
        RequiredSkill("react", "React", "advanced", None, "essential"),
        RequiredSkill("docker", "Docker", "intermediate", None, "essential"),
        RequiredSkill("python", "Python", "basic", None, "optional"),
    )

    score = engine.score(profile, requirements, {})

    assert score.exact_score == 0.3333
    assert score.semantic_score == 0.0
    assert score.final_score == 0.2


def test_semantic_miss_is_excluded_and_hit_at_threshold_is_included() -> None:
    normalizer = DefaultSkillNormalizer()
    engine = RuleBasedMatchingEngine(normalizer, make_settings())
    profile = make_profile(CandidateSkill(name="Python", proficiency="basic"))
    requirements = make_requirements(
        RequiredSkill("docker", "Docker", "intermediate", None, "essential"),
        RequiredSkill("k8s", "Kubernetes", "intermediate", None, "optional"),
    )

    score = engine.score(
        profile,
        requirements,
        {
            "docker": SemanticMatch("docker", "Python", 0.7499),
            "kubernetes": SemanticMatch("kubernetes", "Python", 0.75),
        },
    )

    assert score.semantic_score == 0.75
    assert score.final_score == 0.3


def test_final_score_uses_configured_weights() -> None:
    normalizer = DefaultSkillNormalizer()
    settings = Settings(semantic_threshold=0.75, weight_exact=0.6, weight_semantic=0.4)
    engine = RuleBasedMatchingEngine(normalizer, settings)
    profile = make_profile(CandidateSkill(name="React", proficiency="advanced"))
    requirements = make_requirements(
        RequiredSkill("react", "React", "advanced", None, "essential"),
        RequiredSkill("docker", "Docker", "intermediate", None, "optional"),
    )

    score = engine.score(
        profile,
        requirements,
        {"docker": SemanticMatch("docker", "React", 0.8)},
    )

    assert score.final_score == round(0.6 * 0.5 + 0.4 * 0.8, 4)


def test_gap_analysis_handles_null_required_level_and_importance() -> None:
    analysis = RuleBasedGapAnalysis(DefaultSkillNormalizer(), semantic_threshold=0.75)
    profile = make_profile(CandidateSkill(name="Python", proficiency="basic"))
    requirements = make_requirements(
        RequiredSkill("unknown-level", "Docker", None, None, "essential"),
        RequiredSkill("known-level", "Kubernetes", "intermediate", None, "optional"),
    )

    gaps = analysis.analyze(profile, requirements)

    assert [gap.skill_id for gap in gaps] == ["known-level"]
    assert gaps[0].current_level == "none"
    assert gaps[0].required_level == "intermediate"
    assert gaps[0].priority == 2


def test_semantic_match_does_not_infer_proficiency() -> None:
    analysis = RuleBasedGapAnalysis(DefaultSkillNormalizer(), semantic_threshold=0.75)
    profile = make_profile(CandidateSkill(name="Python", proficiency="basic"))
    requirements = make_requirements(
        RequiredSkill("docker", "Docker", "advanced", None, "essential")
    )

    gaps = analysis.analyze(
        profile,
        requirements,
        {"docker": SemanticMatch("docker", "Python", 0.9)},
    )

    assert len(gaps) == 1
    assert gaps[0].current_level == "basic"
    assert gaps[0].priority == 1


def test_similarity_is_clamped_to_contract_range() -> None:
    assert clamp_similarity(-0.00001) == 0.0
    assert clamp_similarity(1.00001) == 1.0
    assert 0.0 <= clamp_similarity(0.82) <= 1.0


def test_no_external_ai_or_vector_database_dependencies_in_matcher() -> None:
    source = Path("app/services/bert_semantic_matcher.py").read_text(encoding="utf-8").lower()

    assert "requests" not in source
    assert "httpx" not in source
    assert "pgvector" not in source
    assert "pinecone" not in source
    assert "chroma" not in source