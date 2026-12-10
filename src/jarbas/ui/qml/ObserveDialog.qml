import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Escolha do que observar antes de ligar a observação. Nada é gravado até o clique em
// "Começar a observar"; o indicador vermelho fica visível enquanto ela estiver ligada.
AppDialog {
    id: dialog
    objectName: "observePopup"

    title: "Observar para sugerir automações"
    subtitle: "O Jarbas anota o que você faz para propor automações. Os eventos ficam só neste "
              + "computador; ao motor vai apenas um resumo, sem títulos de janela nem endereços completos."
    dialogWidth: 520

    component SourceOption: CheckBox {
        id: box
        property string help: ""
        Layout.fillWidth: true
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontMd
        indicator: Rectangle {
            x: box.leftPadding
            anchors.verticalCenter: parent.verticalCenter
            width: 18
            height: 18
            radius: 5
            color: box.checked ? Theme.accent : "transparent"
            border.width: box.visualFocus ? 2 : 1.5
            border.color: box.checked || box.visualFocus ? Theme.accent : Theme.borderStrong
            Icon {
                anchors.centerIn: parent
                visible: box.checked
                name: "check"
                size: 14
                strokeWidth: 2.4
                color: Theme.accentText
            }
        }
        contentItem: ColumnLayout {
            spacing: 0
            Text {
                leftPadding: box.indicator.width + Theme.s3
                text: box.text
                color: Theme.text
                font: box.font
            }
            Text {
                visible: box.help.length > 0
                leftPadding: box.indicator.width + Theme.s3
                text: box.help
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm
            }
        }
    }

    SourceOption {
        id: srcHistorico
        objectName: "observeSource_historico"
        text: "Histórico do Jarbas"
        help: "Comandos e ações pedidos ao Jarbas."
        checked: true
    }
    SourceOption {
        id: srcApps
        objectName: "observeSource_apps"
        text: "Apps e janelas"
        help: "Qual app está em uso (só no Windows)."
    }
    SourceOption {
        id: srcArquivos
        objectName: "observeSource_arquivos"
        text: "Arquivos e pastas"
        help: "Mudanças nas pastas permitidas que você marcar."
    }
    ColumnLayout {
        Layout.fillWidth: true
        Layout.leftMargin: Theme.s6
        visible: srcArquivos.checked
        spacing: 0
        Text {
            visible: folderRepeater.count === 0
            text: "Nenhuma pasta permitida na configuração."
            color: Theme.textFaint
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
        }
        Repeater {
            id: folderRepeater
            model: typeof observe !== "undefined" ? observe.allowedFolders : []
            SourceOption { objectName: "observeFolder"; text: modelData; checked: false }
        }
    }
    SourceOption {
        id: srcNavegador
        objectName: "observeSource_navegador"
        text: "Navegador (Chrome)"
        help: "Só os domínios visitados no período."
    }

    actions: [
        AppButton {
            text: "Cancelar"
            variant: "ghost"
            onClicked: dialog.close()
        },
        AppButton {
            objectName: "observeStartConfirm"
            text: "Começar a observar"
            variant: "primary"
            iconName: "eye"
            onClicked: {
                var sources = []
                if (srcHistorico.checked) sources.push("historico")
                if (srcApps.checked) sources.push("apps")
                if (srcArquivos.checked) sources.push("arquivos")
                if (srcNavegador.checked) sources.push("navegador")
                var folders = []
                for (var i = 0; i < folderRepeater.count; i++) {
                    var box = folderRepeater.itemAt(i)
                    if (box && box.checked) folders.push(box.text)
                }
                observe.startWith(sources, folders)
                dialog.close()
            }
        }
    ]
}
