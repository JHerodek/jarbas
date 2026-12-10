import QtQuick
import QtQuick.Controls

// Pomodoro: tempo restante, etapa atual e os quatro botões. Tudo vem de PomodoroView.
Column {
    id: pomodoro
    required property var view
    anchors.fill: parent
    spacing: 6

    Text {
        objectName: "pomodoroTime"
        text: pomodoro.view.timeText
        color: "#e6edf3"
        font.pixelSize: 40
        font.bold: true
    }
    Text {
        objectName: "pomodoroStep"
        text: pomodoro.view.stepText
        color: "#9fb0c3"
        font.pixelSize: 14
    }
    Text {
        objectName: "pomodoroCycles"
        text: pomodoro.view.cycleText
        color: "#9fb0c3"
        font.pixelSize: 12
    }
    Text {
        objectName: "pomodoroMessage"
        visible: text.length > 0
        width: parent.width
        text: pomodoro.view.message
        color: "#e6edf3"
        wrapMode: Text.WordWrap
    }
    Row {
        spacing: 6
        Button {
            objectName: "pomodoroStart"
            text: "Iniciar"
            enabled: !pomodoro.view.running && !pomodoro.view.paused
            onClicked: pomodoro.view.start()
        }
        Button {
            objectName: "pomodoroPause"
            text: "Pausar"
            enabled: pomodoro.view.running
            onClicked: pomodoro.view.pause()
        }
        Button {
            objectName: "pomodoroResume"
            text: "Retomar"
            enabled: pomodoro.view.paused
            onClicked: pomodoro.view.resume()
        }
        Button {
            objectName: "pomodoroReset"
            text: "Reiniciar"
            onClicked: pomodoro.view.reset()
        }
    }

    // Tempos editáveis: a ponte valida e grava no config.toml; valor inválido só mostra o aviso.
    Row {
        spacing: 6
        Column {
            spacing: 2
            Label { text: "Foco (min)" }
            TextField {
                id: focusField
                objectName: "pomodoroFocus"
                width: 70
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.focusText
            }
        }
        Column {
            spacing: 2
            Label { text: "Pausa curta" }
            TextField {
                id: shortField
                objectName: "pomodoroShort"
                width: 70
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.shortText
            }
        }
        Column {
            spacing: 2
            Label { text: "Pausa longa" }
            TextField {
                id: longField
                objectName: "pomodoroLong"
                width: 70
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.longText
            }
        }
        Column {
            spacing: 2
            Label { text: "Focos até pausa longa" }
            TextField {
                id: countField
                objectName: "pomodoroCount"
                width: 70
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.countText
            }
        }
    }
    Button {
        objectName: "pomodoroSaveSettings"
        text: "Salvar tempos"
        onClicked: pomodoro.view.saveSettings(focusField.text, shortField.text, longField.text, countField.text)
    }
    Text {
        objectName: "pomodoroSettingsError"
        visible: pomodoro.view.settingsError.length > 0
        width: parent.width
        text: pomodoro.view.settingsError
        color: "#ffb4a8"
        wrapMode: Text.WordWrap
    }
}
