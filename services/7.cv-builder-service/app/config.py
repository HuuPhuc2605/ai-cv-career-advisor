"""Runtime configuration checks for the CV Builder API and worker."""
import os


def configure_runtime() -> None:
    """Validate required runtime settings without exposing secret values.

    Docker Compose supplies these values from ``advisor.env``.  Keeping the
    validation here makes a manually started container fail with an actionable
    message instead of an opaque ``KeyError``.
    """
    os.environ.setdefault('CV_BUILDER_MODEL', os.getenv('ADVISOR_MODEL', ''))
    os.environ.setdefault('JWT_CLOCK_SKEW_SECONDS', '30')

    missing = [name for name in ('SUPABASE_URL', 'SUPABASE_SECRET_KEY', 'GEMINI_API_KEY')
               if not os.getenv(name)]
    if not os.getenv('CV_BUILDER_MODEL'):
        missing.append('CV_BUILDER_MODEL (or ADVISOR_MODEL)')
    internal_key = os.getenv('CV_BUILDER_INTERNAL_KEY', '')
    if len(internal_key) < 32:
        missing.append('CV_BUILDER_INTERNAL_KEY (at least 32 characters)')

    if missing:
        names = ', '.join(missing)
        raise RuntimeError(
            'CV Builder runtime configuration is incomplete: '
            f'{names}. Start it with scripts/start-cv-builder.ps1 or provide '
            'the same env file used by Docker Compose.'
        )
