import QtQuick
import QtQuick.Controls.Basic
import theme

TextField {
    id: control

    // Unified light-surface input control resilient to Windows Dark Mode & High Contrast palettes
    property bool mono: false
    property bool hasError: false
    property bool pill: false
    property int customRightPadding: 12

    implicitHeight: Theme.controlHeight
    leftPadding: 12
    rightPadding: customRightPadding
    topPadding: 0
    bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    activeFocusOnTab: true
    clip: true

    font.family: control.mono ? Theme.fontMono : Theme.fontSans
    font.pixelSize: control.mono ? Theme.fontSm : Theme.fontBody

    // Explicit high-contrast foreground, placeholder, and selection colors (never inherit Dark Mode white text)
    color: control.enabled ? Theme.text : Theme.text3
    placeholderTextColor: Theme.text3
    selectionColor: Theme.primaryContainer
    selectedTextColor: Theme.textOnPrimaryContainer

    palette.text: control.enabled ? Theme.text : Theme.text3
    palette.windowText: control.enabled ? Theme.text : Theme.text3
    palette.placeholderText: Theme.text3
    palette.base: Theme.field
    palette.highlight: Theme.primaryContainer
    palette.highlightedText: Theme.textOnPrimaryContainer

    background: Rectangle {
        radius: control.pill ? Theme.radiusPill : Theme.radiusField
        color: control.enabled ? Theme.field : Theme.idleBg
        border.width: control.hasError || control.activeFocus ? 2 : 1
        border.color: {
            if (control.hasError)
                return Theme.bad
            if (control.activeFocus)
                return Theme.primary
            return Theme.divider
        }
    }
}
