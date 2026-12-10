import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Tela de automações: lista, criar, aprovar, pausar, rodar agora e ver o log. Só chama o
// controlador `controller` (AutomationsController); nenhuma regra de negócio fica aqui.
Popup {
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

    anchors.centerIn: Overlay.overlay
    modal: true
    padding: 16
    width: 640

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        Label { text: "Automações"; font.bold: true; font.pixelSize: 18 }

        Label {
            visible: popup.rows.length === 0
            text: "Nenhuma automação ainda. Crie a primeira abaixo."
            opacity: 0.7
        }

        ListView {
            id: list
            objectName: "automationsList"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 180)
            clip: true
            model: popup.rows
            spacing: 4
            delegate: RowLayout {
                required property var modelData
                width: ListView.view.width
                spacing: 6
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Label { text: modelData.name; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                    Label {
                        text: modelData.schedule + " · " + modelData.status + " · próxima: " + modelData.next_run
                        font.pixelSize: 11
                        opacity: 0.7
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
                Button {
                    objectName: "approveButton"
                    text: "Aprovar"
                    visible: !modelData.approved
                    onClicked: popup.controller.approve(modelData.id)
                }
                Button {
                    objectName: "toggleButton"
                    text: modelData.active ? "Pausar" : "Religar"
                    onClicked: popup.controller.toggleActive(modelData.id)
                }
                Button {
                    objectName: "runNowButton"
                    text: "Rodar agora"
                    onClicked: popup.controller.runNow(modelData.id)
                }
                Button {
                    objectName: "logButton"
                    text: "Ver log"
                    onClicked: popup.logId = modelData.id
                }
            }
        }

        Label { visible: popup.logId !== 0; text: "Log"; font.bold: true }
        ListView {
            objectName: "automationsLog"
            visible: popup.logId !== 0
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 120)
            clip: true
            model: popup.logRows
            delegate: Label {
                required property var modelData
                width: ListView.view.width
                text: modelData.started + " · " + modelData.status + " (" + modelData.origin + ")"
                      + (modelData.summary ? " — " + modelData.summary : "")
                elide: Text.ElideRight
                font.pixelSize: 11
            }
        }
        Label {
            visible: popup.logId !== 0 && popup.logRows.length === 0
            text: "Sem execuções ainda."
            opacity: 0.7
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#445" }

        Label { text: "Nova automação"; font.bold: true }
        TextField { id: nameField; objectName: "nameField"; Layout.fillWidth: true; placeholderText: "Nome" }
        TextField {
            id: promptField
            objectName: "promptField"
            Layout.fillWidth: true
            placeholderText: "O que o Jarbas deve fazer (instrução ao motor)"
        }
        RowLayout {
            spacing: 6
            ComboBox {
                id: kindBox
                objectName: "kindBox"
                model: popup.kinds
                textRole: "label"
                valueRole: "key"
            }
            TextField {
                id: timesField
                objectName: "timesField"
                Layout.fillWidth: true
                visible: kindBox.currentValue !== "intervalo"
                placeholderText: "Horários (1 a 3), como 09:00, 18:00"
            }
            TextField {
                id: daysField
                objectName: "daysField"
                visible: kindBox.currentValue === "semanal" || kindBox.currentValue === "mensal"
                placeholderText: kindBox.currentValue === "semanal" ? "Dias: seg, qua" : "Dia do mês (1 a 28)"
            }
            TextField {
                id: intervalField
                objectName: "intervalField"
                Layout.fillWidth: true
                visible: kindBox.currentValue === "intervalo"
                placeholderText: "Intervalo em minutos (mín. 15)"
            }
        }
        Label {
            Layout.fillWidth: true
            visible: text.length > 0
            wrapMode: Text.WordWrap
            text: popup.controller ? popup.controller.message : ""
            color: "#9fd3ff"
        }
        RowLayout {
            Item { Layout.fillWidth: true }
            Button { text: "Fechar"; onClicked: popup.close() }
            Button {
                objectName: "createButton"
                text: "Criar"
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
        }
    }
}
