import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "sumoward.idle-timeouts"

  readonly property string program: decodeURIComponent(Qt.resolvedUrl("omarchy-idle-timeouts").toString().replace(/^file:\/\//, ""))
  readonly property string shellJsonPath: (Quickshell.env("XDG_CONFIG_HOME") || Quickshell.env("HOME") + "/.config") + "/omarchy/shell.json"

  property var statusData: null
  property bool popupOpen: false
  property bool refreshPending: false
  property bool busy: false
  property bool hasError: false

  readonly property int screensaverSec: statusData && statusData.screensaver !== undefined ? Number(statusData.screensaver) : 150
  readonly property int lockSec: statusData && statusData.lock !== undefined ? Number(statusData.lock) : 300
  readonly property string screensaverLabel: statusData && statusData.screensaver_label ? statusData.screensaver_label : "2.5m"
  readonly property string lockLabel: statusData && statusData.lock_label ? statusData.lock_label : "5m"
  readonly property bool stayAwake: statusData !== null ? Boolean(statusData.stay_awake) : false
  readonly property string activePreset: statusData && statusData.active_preset ? statusData.active_preset : "default"

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  function refresh() {
    if (statusProcess.running) {
      refreshPending = true
      return
    }
    statusProcess.running = true
  }

  function runCli(args) {
    if (actionProcess.running) return
    busy = true
    actionProcess.command = [root.program].concat(args)
    actionProcess.running = true
  }

  Component.onCompleted: refresh()

  FileView {
    path: root.statusData === null ? "" : root.shellJsonPath
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.refresh()
  }

  Timer {
    interval: 30000
    repeat: true
    running: true
    onTriggered: root.refresh()
  }

  Process {
    id: statusProcess
    command: [root.program, "status", "--json"]
    stdout: StdioCollector {
      onStreamFinished: {
        if (!text.trim()) return
        try {
          root.statusData = JSON.parse(text)
          root.hasError = false
        } catch (err) {
          root.hasError = true
        }
      }
    }
    onExited: function(exitCode) {
      if (exitCode !== 0) root.hasError = true
      if (root.refreshPending) {
        root.refreshPending = false
        Qt.callLater(root.refresh)
      }
    }
  }

  Process {
    id: actionProcess
    onExited: function(exitCode) {
      root.busy = false
      if (exitCode !== 0) root.hasError = true
      root.refresh()
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: {
      if (root.statusData && root.statusData.bar_text) return root.statusData.bar_text
      return "Idle"
    }
    dimmed: !root.stayAwake && root.screensaverSec === 0 && root.lockSec === 0
    fixedHeight: vertical ? labelWidth + 16 : -1
    textRotation: vertical ? 90 : 0
    tooltipText: root.statusData && root.statusData.tooltip
      ? root.statusData.tooltip
      : "Idle Timeouts. Left-click to edit shell.json timeouts, right-click to toggle Stay Awake."
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) {
        root.runCli(["stay-awake", "toggle"])
      } else {
        root.popupOpen = !root.popupOpen
        if (root.popupOpen) root.refresh()
      }
    }
  }

  PopupWindow {
    id: popup
    visible: root.popupOpen
    anchor.item: button
    anchor.edges: Edges.Bottom
    anchor.gravity: Edges.Bottom
    implicitWidth: 370
    implicitHeight: panelContent.implicitHeight + 28
    color: "transparent"

    Rectangle {
      anchors.fill: parent
      radius: Commons.Style.cornerRadius
      color: Commons.Color.popups.background
      border.width: 1
      border.color: Commons.Style.normalBorderColor

      ColumnLayout {
        id: panelContent
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
          Layout.fillWidth: true
          spacing: 8

          Text {
            text: "Idle & Lock Timeouts"
            color: Commons.Color.foreground
            font.family: Commons.Style.fontFamily
            font.pixelSize: Commons.Style.fontBaseSize + 2
            font.bold: true
            Layout.fillWidth: true
          }

          Rectangle {
            radius: 6
            color: root.stayAwake ? Commons.Color.warning : Commons.Color.accent
            implicitWidth: awakeBadge.implicitWidth + 14
            implicitHeight: awakeBadge.implicitHeight + 6

            Text {
              id: awakeBadge
              anchors.centerIn: parent
              text: root.stayAwake ? "Stay Awake" : "Active"
              color: Commons.Color.popups.background
              font.family: Commons.Style.fontFamily
              font.pixelSize: Commons.Style.fontBaseSize - 2
              font.bold: true
            }
          }
        }

        Rectangle {
          Layout.fillWidth: true
          implicitHeight: controlsCol.implicitHeight + 16
          radius: Commons.Style.cornerRadius - 2
          color: Commons.Color.popups.background

          ColumnLayout {
            id: controlsCol
            anchors.fill: parent
            anchors.margins: 8
            spacing: 8

            RowLayout {
              Layout.fillWidth: true
              spacing: 6

              Text {
                text: "Screensaver"
                color: Commons.Color.muted
                font.family: Commons.Style.fontFamily
                font.pixelSize: Commons.Style.fontBaseSize - 1
                Layout.fillWidth: true
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "-1m"; color: Commons.Color.foreground; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["step", "screensaver", "-60"]) }
              }

              Text {
                text: root.screensaverLabel
                color: Commons.Color.foreground
                font.family: Commons.Style.fontFamily
                font.pixelSize: Commons.Style.fontBaseSize - 1
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                Layout.preferredWidth: 52
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "+1m"; color: Commons.Color.foreground; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["step", "screensaver", "60"]) }
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "Off"; color: Commons.Color.muted; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["set", "--screensaver", "0"]) }
              }
            }

            RowLayout {
              Layout.fillWidth: true
              spacing: 6

              Text {
                text: "Auto-Lock"
                color: Commons.Color.muted
                font.family: Commons.Style.fontFamily
                font.pixelSize: Commons.Style.fontBaseSize - 1
                Layout.fillWidth: true
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "-1m"; color: Commons.Color.foreground; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["step", "lock", "-60"]) }
              }

              Text {
                text: root.lockLabel
                color: Commons.Color.foreground
                font.family: Commons.Style.fontFamily
                font.pixelSize: Commons.Style.fontBaseSize - 1
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                Layout.preferredWidth: 52
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "+1m"; color: Commons.Color.foreground; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["step", "lock", "60"]) }
              }

              Rectangle {
                implicitWidth: 32
                implicitHeight: 26
                radius: 5
                color: Commons.Color.popups.background
                border.width: 1
                border.color: Commons.Style.normalBorderColor
                Text { anchors.centerIn: parent; text: "Off"; color: Commons.Color.muted; font.family: Commons.Style.fontFamily; font.pixelSize: Commons.Style.fontBaseSize - 2 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runCli(["set", "--lock", "0"]) }
              }
            }
          }
        }

        Text {
          text: "Presets"
          color: Commons.Color.muted
          font.family: Commons.Style.fontFamily
          font.pixelSize: Commons.Style.fontBaseSize - 1
          font.bold: true
        }

        GridLayout {
          Layout.fillWidth: true
          columns: 2
          columnSpacing: 8
          rowSpacing: 8

          Repeater {
            model: [
              { id: "default", label: "Default (2.5m / 5m)" },
              { id: "relaxed", label: "Relaxed (5m / 10m)" },
              { id: "presentation", label: "Long (15m / 30m)" },
              { id: "never", label: "Never (Off / Off)" }
            ]

            Rectangle {
              required property var modelData
              Layout.fillWidth: true
              implicitHeight: 30
              radius: 6
              color: root.activePreset === modelData.id ? Commons.Color.accent : Commons.Color.popups.background
              border.width: 1
              border.color: root.activePreset === modelData.id ? Commons.Color.accent : Commons.Style.normalBorderColor

              Text {
                anchors.centerIn: parent
                text: modelData.label
                color: root.activePreset === modelData.id ? Commons.Color.popups.background : Commons.Color.foreground
                font.family: Commons.Style.fontFamily
                font.pixelSize: Commons.Style.fontBaseSize - 2
                font.bold: root.activePreset === modelData.id
              }

              MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.runCli(["preset", modelData.id])
              }
            }
          }
        }

        RowLayout {
          Layout.fillWidth: true
          spacing: 8

          Rectangle {
            Layout.fillWidth: true
            implicitHeight: 32
            radius: 6
            color: root.stayAwake ? Commons.Color.warning : Commons.Color.popups.background
            border.width: 1
            border.color: root.stayAwake ? Commons.Color.warning : Commons.Style.normalBorderColor

            Text {
              anchors.centerIn: parent
              text: root.stayAwake ? "Allow Sleep" : "Stay Awake"
              color: root.stayAwake ? Commons.Color.popups.background : Commons.Color.foreground
              font.family: Commons.Style.fontFamily
              font.pixelSize: Commons.Style.fontBaseSize - 1
              font.bold: root.stayAwake
            }

            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: root.runCli(["stay-awake", "toggle"])
            }
          }

          Rectangle {
            implicitWidth: 74
            implicitHeight: 32
            radius: 6
            color: Commons.Color.popups.background
            border.width: 1
            border.color: Commons.Style.normalBorderColor

            Text {
              anchors.centerIn: parent
              text: "Close"
              color: Commons.Color.foreground
              font.family: Commons.Style.fontFamily
              font.pixelSize: Commons.Style.fontBaseSize - 1
            }

            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: root.popupOpen = false
            }
          }
        }
      }
    }
  }
}
