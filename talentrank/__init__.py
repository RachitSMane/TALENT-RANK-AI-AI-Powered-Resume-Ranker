"""TalentRank: local, explainable resume-to-job evaluation engine."""
from .engine import evaluate, evaluate_paths
from .explainability import compare_candidates
from .models import ENGINE_VERSION, ScoringConfig
from .reporting import render_csv, render_html, render_markdown
from .validation import ValidationError

__version__ = ENGINE_VERSION
__all__ = ["evaluate", "evaluate_paths", "compare_candidates", "ScoringConfig", "ValidationError",
           "render_markdown", "render_csv", "render_html", "__version__"]
