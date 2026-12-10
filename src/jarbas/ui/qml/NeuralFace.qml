import QtQuick
import Jarbas.Face

// Rosto Matrix: um rosto que surge da própria chuva de código. Recebe estado e amplitude;
// o desenho e a animação ficam em Python (NeuralFaceItem). Este arquivo só descreve a tela e o
// relógio de quadros.
Item {
    id: face

    property bool lowPower: false
    property string faceState: "idle"
    property real amplitude: 0.0

    readonly property alias columnCount: canvas.columnCount

    // 60 quadros por segundo no modo normal; 30 no modo leve (spec: Desempenho).
    readonly property int frameIntervalMs: lowPower ? 33 : 16

    // Proporção do rosto (cerca de 3:2); o desenho se ajusta sem deformar.
    implicitWidth: 480
    implicitHeight: 322

    NeuralFaceItem {
        id: canvas
        objectName: "canvas"
        anchors.fill: parent
        lowPower: face.lowPower
        faceState: face.faceState
        amplitude: face.amplitude
    }

    Timer {
        interval: face.frameIntervalMs
        repeat: true
        running: face.visible
        onTriggered: canvas.advance(interval / 1000.0)
    }
}
