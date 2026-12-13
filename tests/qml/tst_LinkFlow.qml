import QtQuick
import QtTest
import theme
import "../../src/flightlink_desktop/qml/components"

Item {
    width: 600
    height: 160
    LinkWireCard { id: wire; anchors.fill: parent }
    TestCase {
        name: "LinkFlow"
        when: windowShown
        function test_independent_segments() {
            wire.routerRunning = true
            wire.fcOnline = true
            compare(wire.leftFlow, false)
            wire.rxTraffic = true
            wire.txTraffic = true
            compare(wire.leftFlow, true)
            compare(wire.rightFlow, false)
            wire.gcsConnected = true
            compare(wire.rightFlow, true)
            wire.txTraffic = false
            compare(wire.rightFlow, false)
            wire.txTraffic = true
            wire.fcOnline = false
            compare(wire.leftFlow, false)
            compare(wire.rightFlow, false)
            compare(wire.rightConnected, true)
            wire.fcOnline = true
            wire.liveActive = false
            compare(wire.leftFlow || wire.rightFlow, false)
            wire.liveActive = true
            wire.visible = false
            compare(wire.leftFlow || wire.rightFlow, false)
            wire.visible = true
            Theme.reducedMotion = true
            compare(wire.leftFlow || wire.rightFlow, false)
            Theme.reducedMotion = false
            wire.routerRunning = false
            compare(wire.leftFlow || wire.rightFlow, false)
        }
    }
}
