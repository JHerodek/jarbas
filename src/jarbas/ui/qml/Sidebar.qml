import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Barra lateral: nova conversa, atalhos para as áreas do app, conversas recentes e
// configurações. Só emite sinais e chama o controlador do chat; nada de regra aqui.
Rectangle {
    id: sidebar

    property bool widgetsOpen: false
    signal collapseRequested()
    signal openAutomations()
    signal toggleWidgets()
    signal openObserve()
    signal openSettings()
    signal deleteRequested(int conversationId, string title)

    readonly property bool hasObserve: typeof observe !== "undefined"
    readonly property bool hasAutomations: typeof automations !== "undefined"

    color: Theme.sidebar

    Rectangle {
        anchors.right: parent.right
        width: 1
        height: parent.height
        color: Theme.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s3
        anchors.rightMargin: Theme.s3 + 1
        spacing: Theme.s1

        // Marca e recolher.
        RowLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: Theme.s2
            Layout.leftMargin: Theme.s1
            spacing: Theme.s2

            Rectangle {
                width: 26
                height: 26
                radius: 13
                gradient: Gradient {
                    GradientStop { position: 0; color: "#7cc4ff" }
                    GradientStop { position: 1; color: "#2a6fb8" }
                }
                Text {
                    anchors.centerIn: parent
                    text: "J"
                    color: "#06121d"
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                    font.weight: Font.Bold
                }
            }
            Text {
                Layout.fillWidth: true
                text: "Jarbas"
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontLg + 1
                font.weight: Font.DemiBold
            }
            IconButton {
                objectName: "sidebarCollapse"
                iconName: "sidebar"
                text: "Recolher a barra lateral"
                shortcut: "Ctrl+B"
                onClicked: sidebar.collapseRequested()
            }
        }

        SidebarItem {
            objectName: "newChatButton"
            Layout.fillWidth: true
            text: "Nova conversa"
            iconName: "plus"
            trailing: "Ctrl+N"
            onClicked: chat.newConversation()
        }
        SidebarItem {
            objectName: "automationsButton"
            Layout.fillWidth: true
            visible: sidebar.hasAutomations
            text: "Automações"
            iconName: "bolt"
            onClicked: sidebar.openAutomations()
        }
        SidebarItem {
            objectName: "widgetsToggle"
            Layout.fillWidth: true
            text: sidebar.widgetsOpen ? "Ocultar widgets" : "Widgets"
            iconName: "grid"
            selected: sidebar.widgetsOpen
            trailing: "Ctrl+J"
            onClicked: sidebar.toggleWidgets()
        }
        SidebarItem {
            objectName: "observeToggle"
            Layout.fillWidth: true
            visible: sidebar.hasObserve
            text: sidebar.hasObserve && observe.active ? "Parar observação" : "Observar"
            iconName: "eye"
            showDot: sidebar.hasObserve && observe.active
            onClicked: {
                if (observe.active) observe.toggle()
                else sidebar.openObserve()
            }
        }

        Text {
            Layout.topMargin: Theme.s4
            Layout.leftMargin: Theme.s3
            Layout.bottomMargin: Theme.s1
            text: "Recentes"
            color: Theme.textFaint
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontXs
            font.weight: Font.DemiBold
            font.letterSpacing: 0.4
        }

        ListView {
            id: conversationList
            objectName: "conversationList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 1
            model: chat.conversations
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: SidebarItem {
                id: row
                required property var modelData
                width: ListView.view.width
                implicitHeight: 34
                text: modelData.title
                selected: modelData.id === chat.conversationId
                font.pixelSize: Theme.fontSm + 1
                rightPadding: deleteButton.visible ? deleteButton.width + Theme.s1 : Theme.s2
                ToolTip.visible: hovered && row.text.length > 28
                ToolTip.delay: 700
                ToolTip.text: row.text
                onClicked: chat.openConversation(modelData.id)

                IconButton {
                    id: deleteButton
                    objectName: "deleteConversation"
                    anchors.right: parent.right
                    anchors.rightMargin: Theme.s1
                    anchors.verticalCenter: parent.verticalCenter
                    size: 26
                    visible: row.hovered || row.selected || activeFocus
                    iconName: "trash"
                    text: "Apagar conversa"
                    onClicked: sidebar.deleteRequested(row.modelData.id, row.modelData.title)
                }
            }

            Text {
                anchors.fill: parent
                anchors.margins: Theme.s3
                visible: conversationList.count === 0
                text: "Suas conversas ficam guardadas aqui, só neste computador."
                color: Theme.textFaint
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm
                wrapMode: Text.WordWrap
            }
        }

        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }

        SidebarItem {
            objectName: "settingsButton"
            Layout.fillWidth: true
            Layout.topMargin: Theme.s1
            text: "Configurações"
            iconName: "sliders"
            trailing: "Ctrl+,"
            onClicked: sidebar.openSettings()
        }
    }
}
