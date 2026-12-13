import QtQuick
import QtQuick.Layouts
import theme

Item {
    id: root

    property int dtuPort: 0
    property string gcsProtocol: "TCP"
    property int gcsPort: 0
    property string dtuPeer: "—"
    property string gcsPeer: "—"
    property bool fcOnline: false
    property bool routerRunning: false
    property string routerStatusText: ""
    property bool gcsConnected: false
    property bool liveActive: true

    implicitHeight: 68

    property bool rxTraffic: false
    property bool txTraffic: false
    readonly property bool leftConnected: routerRunning && fcOnline
    readonly property bool rightConnected: routerRunning && gcsConnected
    readonly property bool canAnimate: visible && liveActive && !Theme.reducedMotion
        && Boolean(Window.window && Window.window.visible && Window.window.visibility !== Window.Minimized)
    readonly property bool leftFlow: canAnimate && leftConnected && rxTraffic
    readonly property bool rightFlow: canAnimate && rightConnected && fcOnline && txTraffic

    component Segment: Item {
        id: segment
        required property bool connected
        required property bool flowing
        clip: true
        height: parent.height
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            height: 2
            color: segment.connected ? Theme.primary : Theme.outline
            opacity: segment.connected ? 0.9 : 0.65
        }
        Rectangle {
            id: dot
            visible: segment.flowing
            width: 28
            height: 4
            radius: 2
            anchors.verticalCenter: parent.verticalCenter
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.flowStart }
                GradientStop { position: 0.5; color: Theme.flowMiddle }
                GradientStop { position: 1.0; color: Theme.flowEnd }
            }
            XAnimator {
                target: dot
                from: -dot.width
                to: segment.width
                duration: Theme.durationFlow
                loops: Animation.Infinite
                running: segment.flowing
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 6

        // Port labels row: centered above DTU↔Router (left half) and Router↔GCS (right half)
        RowLayout {
            Layout.fillWidth: true
            spacing: 0

            Text {
                objectName: "linkWireDtuPortLabel"
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                Layout.minimumWidth: 0
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: qsTr("UDP %1").arg(root.dtuPort)
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                font.weight: Font.Medium
                color: Theme.text2
            }

            Text {
                objectName: "linkWireGcsPortLabel"
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                Layout.minimumWidth: 0
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: qsTr("%1 %2").arg(root.gcsProtocol.toUpperCase()).arg(root.gcsPort)
                font.family: Theme.fontMono
                font.pixelSize: Theme.fontSm
                font.weight: Font.Medium
                color: Theme.text2
            }
        }

        // Wire line with independent DTU↔Router & Router↔GCS segments and optional flow pulse
        Item {
            id: wireTrack
            Layout.fillWidth: true
            Layout.preferredHeight: 10

            Segment {
                anchors.left: parent.left
                anchors.right: parent.horizontalCenter
                connected: root.leftConnected
                flowing: root.leftFlow
            }
            Segment {
                anchors.left: parent.horizontalCenter
                anchors.right: parent.right
                connected: root.rightConnected
                flowing: root.rightFlow
            }

            // Three endpoint dots: DTU, Router, GCS
            Rectangle {
                width: 8; height: 8; radius: 4
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                color: (root.routerRunning && root.fcOnline) ? Theme.primary : Theme.outline
            }
            Rectangle {
                width: 8; height: 8; radius: 4
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                color: root.routerRunning ? Theme.primary : Theme.outline
            }
            Rectangle {
                width: 8; height: 8; radius: 4
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                color: (root.routerRunning && root.gcsConnected) ? Theme.primary : Theme.outline
            }
        }

        // Endpoint titles & peer addresses
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 2
                Text {
                    text: qsTr("DTU")
                    font.family: Theme.fontSans
                    font.pixelSize: Theme.fontMd
                    font.weight: Font.Medium
                    color: Theme.text
                }
                Text {
                    objectName: "linkWireDtuPeerLabel"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    elide: Text.ElideRight
                    text: root.dtuPeer && root.dtuPeer.length > 0 ? root.dtuPeer : "—"
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontXs
                    color: Theme.text3
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 2
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: qsTr("Router")
                    font.family: Theme.fontSans
                    font.pixelSize: Theme.fontMd
                    font.weight: Font.Medium
                    color: Theme.text
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: root.routerRunning ? qsTr("转发中") : (root.routerStatusText || qsTr("未启动"))
                    font.family: Theme.fontSans
                    font.pixelSize: Theme.fontXs
                    color: Theme.text3
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 2
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: qsTr("GCS")
                    font.family: Theme.fontSans
                    font.pixelSize: Theme.fontMd
                    font.weight: Font.Medium
                    color: Theme.text
                }
                Text {
                    objectName: "linkWireGcsPeerLabel"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    horizontalAlignment: Text.AlignRight
                    elide: Text.ElideRight
                    text: root.gcsPeer && root.gcsPeer.length > 0 ? root.gcsPeer : "—"
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fontXs
                    color: Theme.text3
                }
            }
        }
    }
}
