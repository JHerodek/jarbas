import QtQuick
import Jarbas.Face

// Rosto em rede neural. Só recebe configuração; a lógica de desenho fica em Python (NeuralFaceItem).
Item {
    id: face

    property bool lowPower: false
    readonly property alias nodeCount: canvas.nodeCount
    readonly property alias edgeCount: canvas.edgeCount

    implicitWidth: 320
    implicitHeight: 320

    NeuralFaceItem {
        id: canvas
        anchors.fill: parent
        lowPower: face.lowPower
    }
}
