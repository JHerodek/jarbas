import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Jarbas.Face

ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 480
    height: 640
    visible: true
    title: "Jarbas"
    color: "#0b0f14"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        NeuralFace {
            objectName: "face"
            Layout.fillWidth: true
            Layout.preferredHeight: 200
            faceState: chat.faceState
            lowPower: chat.faceLowPower
        }

        ListView {
            id: history
            objectName: "history"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 6
            model: chat.messages
            delegate: Text {
                required property var modelData
                width: history.width
                wrapMode: Text.WordWrap
                color: modelData.role === "user" ? "#9fd3ff" : "#e6edf3"
                text: (modelData.role === "user" ? "Você: " : "Jarbas: ") + modelData.content
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextField {
                id: input
                objectName: "input"
                Layout.fillWidth: true
                placeholderText: "Digite uma mensagem"
                onAccepted: sendButton.clicked()
            }

            Button {
                id: sendButton
                objectName: "sendButton"
                text: "Enviar"
                enabled: !chat.busy && input.text.trim().length > 0
                onClicked: {
                    chat.send(input.text)
                    input.text = ""
                }
            }
        }
    }
}
