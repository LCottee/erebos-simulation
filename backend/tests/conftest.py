"""Shared pytest fixtures for the backend test suite."""

import pytest

from hidden_agenda.content_schemas.models import ContentBundle
from tests.builders import content


@pytest.fixture
def bundle() -> ContentBundle:
    """Provides the real content bundle loaded from `content/`."""
    return content()
      
