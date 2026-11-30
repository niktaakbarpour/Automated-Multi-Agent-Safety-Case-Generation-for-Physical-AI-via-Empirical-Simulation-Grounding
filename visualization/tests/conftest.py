import pytest
from pathlib import Path
@pytest.fixture
def repo_root():
 return Path(__import__('os').environ['SAFETY_REPO_ROOT'])
