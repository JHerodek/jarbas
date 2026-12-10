import os
import sys

import pytest

# Telas Qt nos testes rodam sem janela de verdade, em qualquer sistema.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Testes marcados `windows` são pulados fora do Windows."""
    if sys.platform == "win32":
        return
    skip = pytest.mark.skip(reason="só roda no Windows")
    for item in items:
        if "windows" in item.keywords:
            item.add_marker(skip)
