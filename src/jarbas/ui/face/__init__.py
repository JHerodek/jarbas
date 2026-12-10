"""Rosto em rede neural: geração do grafo de nós e a tela que o desenha.

O componente recebe só estado e amplitude; não conhece motores nem voz.
Importar este pacote registra o tipo QML `Jarbas.Face` (NeuralFace.qml usa).
"""

from jarbas.ui.face.item import NeuralFaceItem

__all__ = ["NeuralFaceItem"]
