import QtQuick
import QtQuick.Controls.Basic
import ".."

// Pomodoro: tempo restante, etapa atual e os quatro botões. Tudo vem de PomodoroView.
Column {
    id: pomodoro
    required property var view
    anchors.fill: parent
    spacing: Theme.s2

    Text {
        objectName: "pomodoroTime"
        text: pomodoro.view.timeText
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 44
        font.weight: Font.Light
        font.features: { "tnum": 1 }
    }
    Text {
        objectName: "pomodoroStep"
        text: pomodoro.view.stepText
        color: Theme.accent
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontMd
        font.weight: Font.DemiBold
    }
    Text {
        objectName: "pomodoroCycles"
        text: pomodoro.view.cycleText
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm
    }
    Text {
        objectName: "pomodoroMessage"
        visible: text.length > 0
        width: parent.width
        text: pomodoro.view.message
        color: Theme.text
        wrapMode: Text.WordWrap
    }
    Flow {
        width: parent.width
        spacing: Theme.s1 + 2
        AppButton {
            objectName: "pomodoroStart"
            variant: "primary"
            compact: true
            text: "Iniciar"
            enabled: !pomodoro.view.running && !pomodoro.view.paused
            onClicked: pomodoro.view.start()
        }
        AppButton {
            objectName: "pomodoroPause"
            compact: true
            text: "Pausar"
            enabled: pomodoro.view.running
            onClicked: pomodoro.view.pause()
        }
        AppButton {
            objectName: "pomodoroResume"
            compact: true
            text: "Retomar"
            enabled: pomodoro.view.paused
            onClicked: pomodoro.view.resume()
        }
        AppButton {
            objectName: "pomodoroReset"
            compact: true
            text: "Reiniciar"
            onClicked: pomodoro.view.reset()
        }
    }

    // Tempos editáveis: a ponte valida e grava no config.toml; valor inválido só mostra o aviso.
    Flow {
        width: parent.width
        spacing: Theme.s2
        Column {
            spacing: 2
            Text { color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: Theme.fontXs; text: "Foco (min)" }
            AppTextField {
                id: focusField
                objectName: "pomodoroFocus"
                width: 64
                implicitHeight: 30
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.focusText
            }
        }
        Column {
            spacing: 2
            Text { color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: Theme.fontXs; text: "Pausa curta" }
            AppTextField {
                id: shortField
                objectName: "pomodoroShort"
                width: 64
                implicitHeight: 30
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.shortText
            }
        }
        Column {
            spacing: 2
            Text { color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: Theme.fontXs; text: "Pausa longa" }
            AppTextField {
                id: longField
                objectName: "pomodoroLong"
                width: 64
                implicitHeight: 30
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.longText
            }
        }
        Column {
            spacing: 2
            Text { color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: Theme.fontXs; text: "Focos até pausa longa" }
            AppTextField {
                id: countField
                objectName: "pomodoroCount"
                width: 64
                implicitHeight: 30
                inputMethodHints: Qt.ImhDigitsOnly
                Component.onCompleted: text = pomodoro.view.countText
            }
        }
    }
    AppButton {
        objectName: "pomodoroSaveSettings"
        compact: true
        text: "Salvar tempos"
        onClicked: pomodoro.view.saveSettings(focusField.text, shortField.text, longField.text, countField.text)
    }
    Text {
        objectName: "pomodoroSettingsError"
        visible: pomodoro.view.settingsError.length > 0
        width: parent.width
        text: pomodoro.view.settingsError
        color: Theme.danger
        wrapMode: Text.WordWrap
    }
}
