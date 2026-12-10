import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Painel de widgets: lista para abrir, cartões com fechar e arrastar. Só chama a ponte
// `widgets` (WidgetPanelBridge); nenhuma regra de negócio fica aqui.
ColumnLayout {
    id: panel
    objectName: "widgetPanel"
    spacing: 6

    // A ponte Python (WidgetPanelBridge) entra por propriedade, não pelo contexto.
    required property var bridge

    readonly property var snapshot: bridge ? JSON.parse(bridge.stateJson) : ({ widgets: [], error: "" })

    // Ações da tela: os botões chamam estas funções, e os testes chamam as mesmas.
    function openWidget(widgetId: string) { bridge.open(widgetId) }
    function closeWidget(widgetId: string) { bridge.close(widgetId) }
    // Chamado ao soltar o cartão: grava a posição (fração da área) pelo painel.
    function moveTo(widgetId: string, px: real, py: real) { bridge.move(widgetId, px, py) }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6

        Repeater {
            model: panel.snapshot.widgets
            delegate: Button {
                required property var modelData
                objectName: "openButton-" + modelData.id
                text: modelData.title
                enabled: !modelData.open
                onClicked: panel.openWidget(modelData.id)
            }
        }

        Item { Layout.fillWidth: true }

        Button {
            objectName: "closeAllButton"
            text: "Fechar todos"
            onClicked: bridge.closeAll()
        }
    }

    Label {
        objectName: "widgetError"
        Layout.fillWidth: true
        visible: panel.snapshot.error.length > 0
        text: panel.snapshot.error
        color: "#ffb4a8"
        wrapMode: Text.WordWrap
    }

    Item {
        id: area
        objectName: "widgetArea"
        Layout.fillWidth: true
        Layout.preferredHeight: 240
        clip: true

        onWidthChanged: if (bridge) bridge.setArea(width, height)
        onHeightChanged: if (bridge) bridge.setArea(width, height)

        Repeater {
            model: panel.snapshot.widgets.filter(function (w) { return w.open })
            delegate: Rectangle {
                id: card
                required property var modelData
                objectName: "card-" + modelData.id
                width: modelData.width
                height: modelData.height
                x: modelData.x * area.width
                y: modelData.y * area.height
                radius: 8
                color: "#141b24"
                border.color: "#2c3a4b"

                Rectangle {
                    id: titleBar
                    objectName: "titleBar-" + modelData.id
                    width: parent.width
                    height: 28
                    radius: 8
                    color: "#1d2733"

                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 8
                        text: modelData.title
                        color: "#e6edf3"
                        font.pixelSize: 13
                    }

                    Button {
                        objectName: "closeButton-" + modelData.id
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 28
                        height: 24
                        text: "×"
                        onClicked: panel.closeWidget(modelData.id)
                    }

                    MouseArea {
                        anchors.fill: parent
                        anchors.rightMargin: 32
                        drag.target: card
                        drag.axis: Drag.XAndYAxis
                        drag.minimumX: 0
                        drag.maximumX: Math.max(0, area.width - card.width)
                        drag.minimumY: 0
                        drag.maximumY: Math.max(0, area.height - card.height)
                        onReleased: panel.moveTo(modelData.id, card.x / Math.max(1, area.width), card.y / Math.max(1, area.height))
                    }
                }
            }
        }
    }
}
