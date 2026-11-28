import pytest
from returnrental.workflow import Session

@pytest.fixture(scope='session')
def session():
    return Session()
