import QtQuick

// Relógio: hora e data vindas de ClockView. Só mostra; a hora vem do widget Python.
Column {
    id: clock
    required property var view
    anchors.fill: parent
    spacing: 4

    Text {
        objectName: "clockTime"
        anchors.horizontalCenter: parent.horizontalCenter
        text: clock.view.timeText
        color: "#e6edf3"
        font.pixelSize: 44
        font.bold: true
    }
    Text {
        objectName: "clockDate"
        anchors.horizontalCenter: parent.horizontalCenter
        text: clock.view.dateText
        color: "#9fb0c3"
        font.pixelSize: 13
    }
}
