import os

# Telas Qt nos testes rodam sem janela de verdade, em qualquer sistema.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
