import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Janela principal: barra lateral (navegação e conversas), conversa ao centro com o rosto,
// painel de widgets à direita. A tela só descreve; a lógica fica nos controladores Python.
ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 1180
    height: 760
    minimumWidth: 640
    minimumHeight: 520
    visible: true
    title: chat.conversationTitle.length > 0 ? chat.conversationTitle + " — Jarbas" : "Jarbas"
    color: Theme.bg
    font.family: Theme.fontFamily
    font.pixelSize: Theme.fontMd

    // Cores dos controles padrão (widgets, menus, dicas) no tema escuro.
    palette {
        window: Theme.surface
        windowText: Theme.text
        base: Theme.bg
        alternateBase: Theme.surface
        text: Theme.text
        button: Theme.surfaceRaised
        buttonText: Theme.text
        highlight: Theme.accent
        highlightedText: Theme.accentText
        placeholderText: Theme.textFaint
        toolTipBase: Theme.surfaceRaised
        toolTipText: Theme.text
        light: Theme.surfaceHover
        midlight: Theme.surfaceRaised
        mid: Theme.borderStrong
        dark: Theme.border
        shadow: "#000000"
        link: Theme.accent
        brightText: "#ffffff"
    }

    readonly property bool hasVoice: typeof voice !== "undefined" && voice !== null
    readonly property bool hasWake: typeof wake !== "undefined" && wake !== null
    readonly property bool hasObserve: typeof observe !== "undefined"
    readonly property bool hasWidgets: typeof widgets !== "undefined" && typeof widgetViews !== "undefined"
    readonly property bool compact: width < 900
    readonly property bool chatEmpty: history.count === 0

    property bool showWidgets: false
    property bool sidebarOpen: width >= 900
    onCompactChanged: sidebarOpen = !compact

    onActiveChanged: {
        // Se a janela perde o foco, a tecla pode ser solta sem avisar: encerra a gravação.
        if (!active && hasVoice) voice.stopListening()
    }

    // Atalhos globais.
    Shortcut { sequence: "Ctrl+N"; onActivated: { chat.newConversation(); composer.focusInput() } }
    Shortcut { sequence: "Ctrl+B"; onActivated: root.sidebarOpen = !root.sidebarOpen }
    Shortcut { sequence: "Ctrl+J"; enabled: root.hasWidgets; onActivated: root.showWidgets = !root.showWidgets }
    Shortcut { sequence: "Ctrl+L"; onActivated: composer.focusInput() }
    Shortcut { sequence: "Ctrl+,"; onActivated: settingsPopup.open() }
    Shortcut { sequence: "Esc"; enabled: chat.busy; onActivated: chat.stop() }

    // Push-to-talk: segurar a tecla da configuração (padrão F4) grava, soltar encerra.
    // As teclas não usadas pelos campos sobem até aqui.
    FocusScope {
        id: content
        anchors.fill: parent
        focus: true

        Keys.onPressed: function (event) {
            if (root.hasVoice && event.key === voice.talkKey && !event.isAutoRepeat) {
                voice.startListening()
                event.accepted = true
            }
        }
        Keys.onReleased: function (event) {
            if (root.hasVoice && event.key === voice.talkKey && !event.isAutoRepeat) {
                voice.stopListening()
                event.accepted = true
            }
        }

        RowLayout {
            anchors.fill: parent
            spacing: 0

            Sidebar {
                id: sidebar
                Layout.fillHeight: true
                Layout.preferredWidth: root.sidebarOpen ? Theme.sidebarWidth : 0
                visible: Layout.preferredWidth > 0
                clip: true
                widgetsOpen: root.showWidgets
                onCollapseRequested: root.sidebarOpen = false
                onOpenAutomations: automationsPopup.open()
                onToggleWidgets: root.showWidgets = !root.showWidgets
                onOpenObserve: observePopup.open()
                onOpenSettings: settingsPopup.open()
                onDeleteRequested: function (conversationId, title) {
                    deleteConfirm.conversationId = conversationId
                    deleteConfirm.conversationTitle = title
                    deleteConfirm.open()
                }
                Behavior on Layout.preferredWidth {
                    NumberAnimation { duration: Theme.durMed; easing.type: Easing.OutCubic }
                }
            }

            // Conversa.
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                // Cabeçalho: título da conversa e estado (observação, motor).
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 52
                    Layout.leftMargin: Theme.s3
                    Layout.rightMargin: Theme.s3
                    spacing: Theme.s2

                    IconButton {
                        objectName: "sidebarOpen"
                        visible: !root.sidebarOpen
                        iconName: "sidebar"
                        text: "Mostrar a barra lateral"
                        shortcut: "Ctrl+B"
                        onClicked: root.sidebarOpen = true
                    }
                    IconButton {
                        visible: !root.sidebarOpen
                        iconName: "plus"
                        text: "Nova conversa"
                        shortcut: "Ctrl+N"
                        onClicked: { chat.newConversation(); composer.focusInput() }
                    }
                    Text {
                        Layout.fillWidth: true
                        Layout.leftMargin: Theme.s2
                        text: chat.conversationTitle.length > 0 ? chat.conversationTitle : "Nova conversa"
                        color: chat.conversationTitle.length > 0 ? Theme.text : Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontMd
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }

                    // Indicador da observação: sempre visível enquanto ela grava.
                    Rectangle {
                        visible: root.hasObserve && observe.active
                        implicitHeight: 28
                        implicitWidth: observeRow.implicitWidth + Theme.s3 * 2
                        radius: 14
                        color: Theme.dangerSoft
                        border.color: Qt.rgba(Theme.danger.r, Theme.danger.g, Theme.danger.b, 0.4)
                        RowLayout {
                            id: observeRow
                            anchors.centerIn: parent
                            spacing: Theme.s2
                            Rectangle {
                                width: 8; height: 8; radius: 4
                                color: Theme.danger
                                SequentialAnimation on opacity {
                                    running: root.hasObserve && observe.active
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 1; to: 0.35; duration: 900 }
                                    NumberAnimation { from: 0.35; to: 1; duration: 900 }
                                }
                            }
                            Text {
                                objectName: "observeIndicator"
                                visible: root.hasObserve && observe.active
                                text: root.hasObserve ? observe.indicator : ""
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontSm
                            }
                        }
                    }

                    // Motor que respondeu por último.
                    Rectangle {
                        implicitHeight: 28
                        implicitWidth: engineRow.implicitWidth + Theme.s3 * 2
                        radius: 14
                        color: Theme.surface
                        border.color: Theme.border
                        RowLayout {
                            id: engineRow
                            anchors.centerIn: parent
                            spacing: Theme.s2
                            Rectangle { width: 7; height: 7; radius: 3.5; color: Theme.success }
                            Text {
                                objectName: "engineLabel"
                                text: chat.engineLabel
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontSm
                            }
                        }
                    }

                    IconButton {
                        visible: root.hasWidgets
                        iconName: "grid"
                        active: root.showWidgets
                        text: root.showWidgets ? "Ocultar widgets" : "Mostrar widgets"
                        shortcut: "Ctrl+J"
                        onClicked: root.showWidgets = !root.showWidgets
                    }
                }

                // Rosto (esfera de energia): grande no começo da conversa, compacto depois.
                EnergyOrb {
                    id: face
                    objectName: "face"
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: root.chatEmpty ? Theme.s5 : 0
                    Layout.preferredHeight: root.chatEmpty ? Math.min(260, root.height * 0.32) : 88
                    Layout.preferredWidth: Layout.preferredHeight
                    faceState: chat.faceState
                    amplitude: chat.amplitude
                    viseme: chat.viseme
                    lowPower: chat.lowPower
                    Behavior on Layout.preferredHeight {
                        NumberAnimation { duration: Theme.durMed; easing.type: Easing.OutCubic }
                    }
                }

                EmptyState {
                    visible: root.chatEmpty
                    Layout.fillWidth: true
                    Layout.maximumWidth: Theme.contentMaxWidth
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: Theme.s4
                    Layout.leftMargin: Theme.s5
                    Layout.rightMargin: Theme.s5
                    onSuggestionPicked: function (text) {
                        composer.text = text
                        composer.focusInput()
                    }
                }

                // Histórico da conversa aberta.
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ListView {
                        id: history
                        objectName: "history"
                        anchors.fill: parent
                        visible: count > 0
                        clip: true
                        spacing: Theme.s5
                        topMargin: Theme.s4
                        bottomMargin: Theme.s4
                        // De baixo para cima: a mensagem mais nova fica presa ao fim da tela,
                        // mesmo quando a altura das respostas muda durante a chegada do texto.
                        model: chat.messages.slice().reverse()
                        verticalLayoutDirection: ListView.BottomToTop
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                        delegate: Item {
                            id: row
                            required property var modelData
                            required property int index
                            width: history.width
                            implicitHeight: message.implicitHeight
                            height: implicitHeight

                            MessageItem {
                                id: message
                                modelData: row.modelData
                                index: row.index
                                streaming: chat.busy && row.index === 0
                                width: Math.min(Theme.contentMaxWidth, row.width - Theme.s5 * 2)
                                anchors.horizontalCenter: parent.horizontalCenter
                            }
                        }
                    }

                    // Volta ao fim quando o usuário rolou para cima.
                    IconButton {
                        objectName: "scrollToEnd"
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: Theme.s3
                        visible: history.visible && history.contentHeight > history.height
                                 && !history.atYEnd
                        iconName: "arrowDown"
                        text: "Ir para a última mensagem"
                        iconColor: Theme.text
                        background: Rectangle {
                            radius: width / 2
                            color: Theme.surfaceRaised
                            border.color: Theme.borderStrong
                        }
                        onClicked: history.positionViewAtBeginning()
                    }
                }

                // Avisos e confirmações, logo acima da caixa de mensagem.
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    Layout.maximumWidth: Theme.contentMaxWidth
                    Layout.alignment: Qt.AlignHCenter
                    Layout.leftMargin: Theme.s5
                    Layout.rightMargin: Theme.s5
                    spacing: Theme.s2

                    Banner {
                        objectName: "observeNotice"
                        Layout.fillWidth: true
                        text: root.hasObserve ? observe.notice : ""
                    }
                    Banner {
                        objectName: "notice"
                        Layout.fillWidth: true
                        text: chat.notice
                        dismissible: true
                        onDismissed: chat.dismissNotice()
                    }
                    Banner {
                        objectName: "voiceError"
                        Layout.fillWidth: true
                        text: root.hasVoice ? voice.error : ""
                    }
                    // Modo mãos livres: o microfone fica aberto enquanto este aviso aparece.
                    Banner {
                        objectName: "wakeIndicator"
                        Layout.fillWidth: true
                        kind: root.hasWake && wake.error.length > 0 ? "warning" : "info"
                        visible: root.hasWake && (wake.active || wake.error.length > 0)
                        text: !root.hasWake ? ""
                              : wake.error.length > 0 ? wake.error
                              : wake.listening ? "Ouvindo o comando…"
                              : "Microfone aberto: diga “Jarbas” para falar."
                    }

                    // Confirmação pedida por voz: vale o "sim" falado ou o botão.
                    Rectangle {
                        objectName: "voicePromptRow"
                        Layout.fillWidth: true
                        visible: chat.voicePrompt.length > 0
                        implicitHeight: promptRow.implicitHeight + Theme.s3 * 2
                        radius: Theme.rLg
                        color: Theme.surface
                        border.color: Theme.borderStrong

                        RowLayout {
                            id: promptRow
                            anchors.fill: parent
                            anchors.margins: Theme.s3
                            anchors.leftMargin: Theme.s4
                            spacing: Theme.s2
                            Icon { name: "mic"; size: 16; color: Theme.accent }
                            Text {
                                objectName: "voicePromptText"
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontMd
                                text: chat.voicePrompt
                            }
                            AppButton {
                                objectName: "voiceNoButton"
                                text: "Não"
                                compact: true
                                onClicked: chat.cancelVoice()
                            }
                            AppButton {
                                objectName: "voiceYesButton"
                                text: "Sim"
                                variant: "primary"
                                compact: true
                                onClicked: chat.confirmVoice()
                            }
                        }
                    }
                }

                Composer {
                    id: composer
                    Layout.fillWidth: true
                    Layout.maximumWidth: Theme.contentMaxWidth
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: Theme.s2
                    Layout.leftMargin: Theme.s5
                    Layout.rightMargin: Theme.s5
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: Theme.s2
                    Layout.bottomMargin: Theme.s3
                    Layout.leftMargin: Theme.s5
                    Layout.rightMargin: Theme.s5
                    Layout.maximumWidth: Theme.contentMaxWidth
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: "O Jarbas pode errar. Ações que mudam arquivos ou rodam comandos pedem a sua confirmação."
                    color: Theme.textFaint
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontXs
                }
            }

            // Painel de widgets à direita.
            Rectangle {
                visible: root.showWidgets && root.hasWidgets
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(480, Math.max(440, root.width * 0.4))
                color: Theme.sidebar

                Rectangle { width: 1; height: parent.height; color: Theme.border }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    anchors.leftMargin: Theme.s3 + 1
                    spacing: Theme.s2

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 28
                        Text {
                            Layout.fillWidth: true
                            Layout.leftMargin: Theme.s1
                            text: "Widgets"
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontMd
                            font.weight: Font.DemiBold
                        }
                        IconButton {
                            iconName: "close"
                            text: "Ocultar widgets"
                            shortcut: "Ctrl+J"
                            onClicked: root.showWidgets = false
                        }
                    }

                    Loader {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        active: root.hasWidgets
                        sourceComponent: WidgetPanel {
                            id: widgetPanel
                            bridge: widgets
                            views: widgetViews
                        }
                    }
                }
            }
        }
    }

    // Pedido de permissão de uma ferramenta (Edit, Write, Bash).
    AppDialog {
        id: confirmPopup
        objectName: "confirmPopup"
        title: "Permitir esta ação?"
        subtitle: "O motor de IA pediu para executar uma ação no seu computador."
        dialogWidth: 480
        closePolicy: Popup.NoAutoClose
        // Abre com o pedido e fecha com a resposta; fechar pelo X vale como "Recusar".
        Connections {
            target: chat
            function onConfirmChanged() {
                if (chat.pendingConfirm.length > 0) confirmPopup.open()
                else confirmPopup.close()
            }
        }
        onClosed: if (chat.pendingConfirm.length > 0) chat.answerConfirmation(false)

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: confirmText.implicitHeight + Theme.s3 * 2
            radius: Theme.rMd
            color: Theme.bg
            border.color: Theme.border
            Text {
                id: confirmText
                objectName: "confirmText"
                anchors.fill: parent
                anchors.margins: Theme.s3
                wrapMode: Text.WrapAnywhere
                text: chat.pendingConfirm
                color: Theme.text
                font.family: Theme.monoFamily
                font.pixelSize: Theme.fontSm
            }
        }

        actions: [
            AppButton {
                objectName: "denyButton"
                text: "Recusar"
                onClicked: chat.answerConfirmation(false)
            },
            AppButton {
                objectName: "allowButton"
                text: "Permitir"
                variant: "primary"
                onClicked: chat.answerConfirmation(true)
            }
        ]
    }

    // Apagar uma conversa: confirmação com o nome dela.
    AppDialog {
        id: deleteConfirm
        objectName: "deleteConfirm"
        property int conversationId: 0
        property string conversationTitle: ""
        title: "Apagar a conversa?"
        dialogWidth: 440

        Text {
            Layout.fillWidth: true
            text: "“" + deleteConfirm.conversationTitle + "” será apagada deste computador. "
                  + "Não dá para desfazer."
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd
            wrapMode: Text.WordWrap
        }

        actions: [
            AppButton { text: "Cancelar"; variant: "ghost"; onClicked: deleteConfirm.close() },
            AppButton {
                objectName: "deleteConversationConfirm"
                text: "Apagar conversa"
                variant: "danger"
                onClicked: {
                    chat.deleteConversation(deleteConfirm.conversationId)
                    deleteConfirm.close()
                }
            }
        ]
    }

    // Apagar tudo o que foi observado.
    AppDialog {
        id: observeConfirm
        objectName: "observeConfirm"
        title: "Apagar tudo o que foi observado?"
        dialogWidth: 440

        Text {
            Layout.fillWidth: true
            text: "Apaga os eventos, os resumos e as sessões, e desliga a observação. Não dá para desfazer."
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd
            wrapMode: Text.WordWrap
        }

        actions: [
            AppButton { text: "Cancelar"; variant: "ghost"; onClicked: observeConfirm.close() },
            AppButton {
                objectName: "observeClearConfirm"
                text: "Apagar dados observados"
                variant: "danger"
                onClicked: {
                    observe.clearAll()
                    observeConfirm.close()
                }
            }
        ]
    }

    ObserveDialog { id: observePopup }

    SettingsDialog {
        id: settingsPopup
        onClearObserveRequested: {
            settingsPopup.close()
            observeConfirm.open()
        }
    }

    AutomationsPopup {
        id: automationsPopup
        controller: typeof automations === "undefined" ? null : automations
    }
}
