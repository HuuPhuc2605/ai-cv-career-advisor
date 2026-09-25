from abc import ABC, abstractmethod
import importlib

from app.schemas import SemanticMatch
from app.core.config import Settings, settings


def clamp_similarity(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 4)

class BertSemanticMatcher(ABC):
    """Local/in-process semantic matcher interface.

    The concrete implementation must load one configured local model and must
    receive only required skills without an exact match.
    """

    @abstractmethod
    def match_unmatched(
        self,
        candidate_skill_names: list[str],
        unmatched_required_skill_names: list[str],
    ) -> dict[str, SemanticMatch]:
        """Return best cosine similarity per unmatched required skill."""
        raise NotImplementedError


class LocalBertSemanticMatcher(BertSemanticMatcher):
    """In-process sentence-transformer matcher with no persisted embeddings."""

    def __init__(self, runtime_settings: Settings = settings) -> None:
        if not runtime_settings.bert_model_name:
            raise ValueError("BERT_MODEL_NAME must be configured")
        self._model_name = runtime_settings.bert_model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            sentence_transformers = importlib.import_module("sentence_transformers")
            self._model = sentence_transformers.SentenceTransformer(self._model_name)
        return self._model

    def match_unmatched(
        self,
        candidate_skill_names: list[str],
        unmatched_required_skill_names: list[str],
    ) -> dict[str, SemanticMatch]:
        if not candidate_skill_names or not unmatched_required_skill_names:
            return {}

        model = self._load_model()
        candidate_embeddings = model.encode(candidate_skill_names, convert_to_tensor=True)
        required_embeddings = model.encode(unmatched_required_skill_names, convert_to_tensor=True)

        sentence_transformers = importlib.import_module("sentence_transformers")
        similarities = sentence_transformers.util.cos_sim(
            required_embeddings, candidate_embeddings
        )
        matches: dict[str, SemanticMatch] = {}
        for required_index, required_name in enumerate(unmatched_required_skill_names):
            candidate_index = int(similarities[required_index].argmax().item())
            matches[required_name] = SemanticMatch(
                required_name=required_name,
                candidate_name=candidate_skill_names[candidate_index],
                cosine_score=clamp_similarity(
                    float(similarities[required_index][candidate_index].item())
                ),
            )
        return matches
