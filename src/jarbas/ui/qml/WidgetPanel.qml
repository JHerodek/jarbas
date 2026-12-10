import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Painel de widgets: lista para abrir, cartões com fechar e arrastar. Só chama a ponte
// `widgets` (WidgetPanelBridge); nenhuma regra de negócio fica aqui.
ColumnLayout {
    id: panel
    objectName: "widgetPanel"
    spacing: Theme.s2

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

    // Abrir widgets: um botão por widget; o já aberto fica marcado.
    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.s2

        Flow {
            Layout.fillWidth: true
            spacing: Theme.s1 + 2

            Repeater {
                model: panel.snapshot.widgets
                delegate: AppButton {
                    required property var modelData
                    objectName: "openButton-" + modelData.id
                    text: modelData.title
                    compact: true
                    variant: modelData.open ? "ghost" : "secondary"
                    enabled: !modelData.open
                    onClicked: panel.openWidget(modelData.id)
                }
            }
        }

        AppButton {
            objectName: "closeAllButton"
            Layout.alignment: Qt.AlignTop
            text: "Fechar todos"
            compact: true
            variant: "ghost"
            onClicked: bridge.closeAll()
        }
    }

    Banner {
        objectName: "widgetError"
        Layout.fillWidth: true
        kind: "danger"
        text: panel.snapshot.error
    }

    Item {
        id: area
        objectName: "widgetArea"
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 380
        clip: true

        onWidthChanged: if (bridge) bridge.setArea(width, height)
        onHeightChanged: if (bridge) bridge.setArea(width, height)

        Text {
            anchors.centerIn: parent
            width: parent.width - Theme.s6
            visible: panel.snapshot.widgets.filter(function (w) { return w.open }).length === 0
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "Abra um widget acima. Arraste o cartão pela barra do título para mudar a posição."
            color: Theme.textFaint
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
        }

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
                width: Math.min(modelData.width, area.width)
                height: modelData.height
                x: modelData.x * area.width
                y: modelData.y * area.height
                radius: Theme.rLg
                color: Theme.surface
                border.color: dragArea.drag.active ? Theme.accent : Theme.border

                Item {
                    id: titleBar
                    objectName: "titleBar-" + modelData.id
                    width: parent.width
                    height: 34

                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: Theme.s3
                        text: modelData.title
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSm + 1
                        font.weight: Font.DemiBold
                    }

                    MouseArea {
                        id: dragArea
                        anchors.fill: parent
                        anchors.rightMargin: 36
                        cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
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

                    IconButton {
                        objectName: "closeButton-" + modelData.id
                        anchors.right: parent.right
                        anchors.rightMargin: Theme.s1
                        anchors.verticalCenter: parent.verticalCenter
                        size: 26
                        iconName: "close"
                        text: "Fechar " + modelData.title
                        onClicked: panel.closeWidget(modelData.id)
                    }

                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 1
                        color: Theme.border
                    }
                }

                // Corpo do cartão: a tela do widget, carregada pelo id com a ponte dele.
                Loader {
                    id: body
                    anchors.top: titleBar.bottom
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: Theme.s3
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
