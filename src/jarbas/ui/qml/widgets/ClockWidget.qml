import QtQuick
import ".."

// Relógio: hora e data vindas de ClockView. Só mostra; a hora vem do widget Python.
Column {
    id: clock
    required property var view
    anchors.fill: parent
    spacing: Theme.s1

    Text {
        objectName: "clockTime"
        anchors.horizontalCenter: parent.horizontalCenter
        text: clock.view.timeText
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 44
        font.weight: Font.Light
        font.features: { "tnum": 1 }
    }
    Text {
        objectName: "clockDate"
        anchors.horizontalCenter: parent.horizontalCenter
        text: clock.view.dateText
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm + 1
    }
}
