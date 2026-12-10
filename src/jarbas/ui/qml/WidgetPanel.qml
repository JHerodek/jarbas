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
    // Pontes das telas dos widgets (WidgetViewsBridge), também por propriedade.
    required property var views

    readonly property var snapshot: bridge ? JSON.parse(bridge.stateJson) : ({ widgets: [], error: "" })

    // Ações da tela: os botões chamam estas funções, e os testes chamam as mesmas.
    function openWidget(widgetId: string) { bridge.open(widgetId) }
    function closeWidget(widgetId: string) { bridge.close(widgetId) }
    // Chamado ao soltar o cartão: grava a posição (fração da área) pelo painel.
    function moveTo(widgetId: string, px: real, py: real) { bridge.move(widgetId, px, py) }

    // Tela de cada widget (arquivo em widgets/). Id sem tela fica vazio.
    readonly property var viewSources: ({
        "relogio": "widgets/ClockWidget.qml",
        "calculadora": "widgets/CalculatorWidget.qml",
        "pomodoro": "widgets/PomodoroWidget.qml",
        "editor-markdown": "widgets/MarkdownEditorWidget.qml",
        "terminal": "widgets/TerminalWidget.qml"
    })
    function sourceFor(widgetId: string): string { return viewSources[widgetId] || "" }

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
        Layout.preferredHeight: 380
        clip: true

        onWidthChanged: if (bridge) bridge.setArea(width, height)
        onHeightChanged: if (bridge) bridge.setArea(width, height)

        // Um cartão por widget, com modelo estável (a contagem não muda): abrir, fechar ou
        // mover outro widget não recria os cartões abertos nem perde o que foi digitado.
        Repeater {
            model: panel.snapshot.widgets.length
            delegate: Rectangle {
                id: card
                required property int index
                readonly property var modelData: panel.snapshot.widgets[index]
                objectName: "card-" + modelData.id
                visible: modelData.open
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
                        onReleased: {
                            panel.moveTo(modelData.id, card.x / Math.max(1, area.width), card.y / Math.max(1, area.height))
                            // Arrastar quebra a ligação de x e y; ela volta a seguir a posição gravada.
                            card.x = Qt.binding(function () { return card.modelData.x * area.width })
                            card.y = Qt.binding(function () { return card.modelData.y * area.height })
                        }
                    }
                }

                // Corpo do cartão: a tela do widget, carregada pelo id com a ponte dele.
                Loader {
                    id: body
                    anchors.top: titleBar.bottom
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 8
                    // A tela só existe com o cartão aberto: fechar descarta o estado dela.
                    readonly property bool open: card.modelData.open
                    onOpenChanged: sync()
                    Component.onCompleted: sync()
                    function sync() {
                        if (!open)
                            source = ""
                        else if (!item)
                            setSource(panel.sourceFor(card.modelData.id),
                                      { "view": panel.views.viewFor(card.modelData.id) })
                    }
                }
            }
        }
    }
}
