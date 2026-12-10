import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Tela de automações: lista, criar, aprovar, pausar, rodar agora e ver o log. Só chama o
// controlador `controller` (AutomationsController); nenhuma regra de negócio fica aqui.
AppDialog {
    id: popup
    objectName: "automationsPopup"

    // O controlador entra por propriedade; nulo em telas de teste que não o registram.
    property var controller: null
    // Automação cujo log está aberto (0 = nenhuma).
    property int logId: 0

    // Lista e log relidos do controlador. A releitura roda logo depois do clique (callLater):
    // trocar o modelo dentro do clique destruiria o botão que ainda está tratando o clique.
    property var rows: []
    property var logRows: []
    function refresh() {
        rows = controller ? JSON.parse(controller.automationsJson) : []
        logRows = (controller && logId !== 0) ? JSON.parse(controller.logJson(logId)) : []
    }
    onControllerChanged: refresh()
    onLogIdChanged: Qt.callLater(refresh)
    Component.onCompleted: refresh()
    Connections {
        target: popup.controller
        function onChanged() { Qt.callLater(popup.refresh) }
    }
    readonly property var kinds: [
        { key: "diaria", label: "Diária" },
        { key: "semanal", label: "Semanal" },
        { key: "mensal", label: "Mensal" },
        { key: "intervalo", label: "Intervalo" }
    ]
    function logName() {
        for (var i = 0; i < rows.length; i++) if (rows[i].id === logId) return rows[i].name
        return ""
    }
    function statusColor(status) {
        if (status === "Ativa") return Theme.success
        if (status === "Pausada") return Theme.textMuted
        return Theme.warning
    }

    title: "Automações"
    subtitle: "Tarefas que o Jarbas roda sozinho no horário marcado. Toda automação nova "
              + "precisa da sua aprovação antes da primeira execução."
    dialogWidth: 720

    component SectionTitle: Text {
        Layout.fillWidth: true
        Layout.topMargin: Theme.s2
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontXs
        font.weight: Font.DemiBold
        font.letterSpacing: 0.6
        font.capitalization: Font.AllUppercase
    }

    SectionTitle { text: "Suas automações"; Layout.topMargin: 0 }

    Rectangle {
        visible: popup.rows.length === 0
        Layout.fillWidth: true
        implicitHeight: 72
        radius: Theme.rLg
        color: Theme.bg
        border.color: Theme.border
        Text {
            anchors.centerIn: parent
            text: "Nenhuma automação ainda. Crie a primeira no formulário abaixo."
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm + 1
        }
    }

    ListView {
        id: list
        objectName: "automationsList"
        visible: popup.rows.length > 0
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 260)
        clip: true
        model: popup.rows
        spacing: Theme.s2
        boundsBehavior: Flickable.StopAtBounds
        delegate: Rectangle {
            id: card
            required property var modelData
            width: ListView.view.width
            implicitHeight: cardRow.implicitHeight + Theme.s3 * 2
            radius: Theme.rLg
            color: popup.logId === modelData.id ? Theme.surfaceRaised : Theme.bg
            border.color: popup.logId === modelData.id ? Theme.borderStrong : Theme.border

            RowLayout {
                id: cardRow
                anchors.fill: parent
                anchors.margins: Theme.s3
                anchors.leftMargin: Theme.s4
                spacing: Theme.s2

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        spacing: Theme.s2
                        Text {
                            text: card.modelData.name
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontMd
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                            Layout.maximumWidth: 260
                        }
                        Rectangle {
                            readonly property color tone: popup.statusColor(card.modelData.status)
                            implicitHeight: 20
                            implicitWidth: statusText.implicitWidth + Theme.s2 * 2
                            radius: 10
                            color: Qt.rgba(tone.r, tone.g, tone.b, 0.14)
                            Text {
                                id: statusText
                                anchors.centerIn: parent
                                text: card.modelData.status
                                color: parent.tone
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontXs
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: card.modelData.schedule + "  ·  próxima: " + card.modelData.next_run
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSm
                        elide: Text.ElideRight
                    }
                }
                AppButton {
                    objectName: "approveButton"
                    text: "Aprovar"
                    variant: "primary"
                    compact: true
                    visible: !card.modelData.approved
                    onClicked: popup.controller.approve(card.modelData.id)
                }
                IconButton {
                    objectName: "toggleButton"
                    iconName: card.modelData.active ? "pause" : "play"
                    text: card.modelData.active ? "Pausar" : "Religar"
                    onClicked: popup.controller.toggleActive(card.modelData.id)
                }
                IconButton {
                    objectName: "runNowButton"
                    iconName: "bolt"
                    text: "Rodar agora"
                    onClicked: popup.controller.runNow(card.modelData.id)
                }
                IconButton {
                    objectName: "logButton"
                    iconName: "list"
                    active: popup.logId === card.modelData.id
                    text: "Ver log"
                    onClicked: popup.logId = card.modelData.id
                }
            }
        }
    }

    // Log da automação escolhida.
    RowLayout {
        visible: popup.logId !== 0
        Layout.fillWidth: true
        SectionTitle { text: "Log · " + popup.logName() }
        AppButton {
            text: "Fechar log"
            variant: "ghost"
            compact: true
            onClicked: popup.logId = 0
        }
    }
    Rectangle {
        visible: popup.logId !== 0
        Layout.fillWidth: true
        implicitHeight: Math.min(logList.contentHeight, 140) + Theme.s3 * 2
        radius: Theme.rLg
        color: Theme.bg
        border.color: Theme.border
        ListView {
            id: logList
            objectName: "automationsLog"
            anchors.fill: parent
            anchors.margins: Theme.s3
            clip: true
            model: popup.logRows
            spacing: Theme.s1
            delegate: Text {
                required property var modelData
                width: ListView.view.width
                text: modelData.started + "  ·  " + modelData.status + " (" + modelData.origin + ")"
                      + (modelData.summary ? " — " + modelData.summary : "")
                color: Theme.textMuted
                elide: Text.ElideRight
                font.family: Theme.monoFamily
                font.pixelSize: Theme.fontXs + 1
            }
        }
        Text {
            anchors.centerIn: parent
            visible: popup.logRows.length === 0
            text: "Sem execuções ainda."
            color: Theme.textFaint
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
        }
    }

    SectionTitle { text: "Nova automação"; Layout.topMargin: Theme.s4 }

    GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: Theme.s3
        rowSpacing: Theme.s1

        FieldLabel { text: "Nome" }
        FieldLabel { text: "Frequência" }
        AppTextField {
            id: nameField
            objectName: "nameField"
            Layout.fillWidth: true
            placeholderText: "ex.: Relatório semanal"
        }
        ComboBox {
            id: kindBox
            objectName: "kindBox"
            Layout.preferredWidth: 200
            implicitHeight: Theme.controlHeight + 2
            model: popup.kinds
            textRole: "label"
            valueRole: "key"
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd
            contentItem: Text {
                leftPadding: Theme.s3
                text: kindBox.displayText
                font: kindBox.font
                color: Theme.text
                verticalAlignment: Text.AlignVCenter
            }
            indicator: Icon {
                x: kindBox.width - width - Theme.s3
                anchors.verticalCenter: parent.verticalCenter
                name: "chevron"
                size: 14
                color: Theme.textMuted
            }
            background: Rectangle {
                radius: Theme.rMd
                color: Theme.bg
                border.width: kindBox.visualFocus ? 2 : 1
                border.color: kindBox.visualFocus ? Theme.accent : Theme.border
            }
        }
    }

    FieldLabel { text: "O que o Jarbas deve fazer"; help: "Instrução enviada ao motor de IA a cada execução." }
    AppTextField {
        id: promptField
        objectName: "promptField"
        Layout.fillWidth: true
        placeholderText: "ex.: Resuma as vendas da semana e salve em relatorios/semana.md"
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.s3

        ColumnLayout {
            visible: kindBox.currentValue !== "intervalo"
            Layout.fillWidth: true
            spacing: Theme.s1
            FieldLabel { text: "Horários"; help: "De 1 a 3, separados por vírgula." }
            AppTextField {
                id: timesField
                objectName: "timesField"
                Layout.fillWidth: true
                placeholderText: "09:00, 18:00"
            }
        }
        ColumnLayout {
            visible: kindBox.currentValue === "semanal" || kindBox.currentValue === "mensal"
            Layout.fillWidth: true
            spacing: Theme.s1
            FieldLabel {
                text: kindBox.currentValue === "semanal" ? "Dias da semana" : "Dia do mês"
                help: kindBox.currentValue === "semanal" ? "Abreviados, separados por vírgula." : "De 1 a 28."
            }
            AppTextField {
                id: daysField
                objectName: "daysField"
                Layout.fillWidth: true
                placeholderText: kindBox.currentValue === "semanal" ? "seg, qua" : "15"
            }
        }
        ColumnLayout {
            visible: kindBox.currentValue === "intervalo"
            Layout.fillWidth: true
            spacing: Theme.s1
            FieldLabel { text: "Intervalo em minutos"; help: "Mínimo de 15 minutos." }
            AppTextField {
                id: intervalField
                objectName: "intervalField"
                Layout.fillWidth: true
                placeholderText: "60"
                inputMethodHints: Qt.ImhDigitsOnly
            }
        }
    }

    Banner {
        Layout.fillWidth: true
        kind: "info"
        text: popup.controller ? popup.controller.message : ""
    }

    actions: [
        AppButton {
            text: "Fechar"
            variant: "ghost"
            onClicked: popup.close()
        },
        AppButton {
            objectName: "createButton"
            text: "Criar automação"
            variant: "primary"
            iconName: "plus"
            onClicked: {
                var id = popup.controller.create(nameField.text, promptField.text, kindBox.currentValue,
                                                 timesField.text, daysField.text, intervalField.text)
                if (id !== 0) {
                    nameField.text = ""
                    promptField.text = ""
                    timesField.text = ""
                    daysField.text = ""
                    intervalField.text = ""
                }
            }
        }
    ]
}
