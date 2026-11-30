import QtQuick
import QtTest
import theme
import "../../src/flightlink_desktop/qml/components"

Item {
    id: root
    width: 640
    height: 640

    // Deliberately inject a Windows Dark Mode / High Contrast style palette (white text on dark base)
    // onto the parent container to prove GroupFormDialog inputs NEVER inherit invisible white text!
    palette.window: "#121212"
    palette.base: "#1E1E1E"
    palette.windowText: "#FFFFFF"
    palette.text: "#FFFFFF"
    palette.placeholderText: "#E6E6E6"
    palette.highlight: "#FFFFFF"
    palette.highlightedText: "#FFFFFF"

    QtObject {
        id: fakeOpsVm
        signal dialogChanged()
        property bool dialogOpen: true
        property string dialogMode: "create"
        property int dialogConfigVersion: 1
        property string draftName: ""
        property string draftDtuPort: ""
        property string draftGcsProtocol: "tcp"
        property string draftGcsPort: ""
        property bool submitting: false
        property bool dryRunning: false
        property string formError: ""
        property var fieldErrors: ({})
        property string dryRunSummary: ""
        property string versionReloadedNotice: ""
        property bool confirmDiscardOpen: false

        function updateDraft(name, dtuPort, proto, gcsPort) {
            draftName = name
            draftDtuPort = dtuPort
            draftGcsProtocol = proto
            draftGcsPort = gcsPort
            dialogChanged()
        }
        function requestCloseDialog() { dialogOpen = false; dialogChanged() }
        function cancelDiscardConfirmation() { confirmDiscardOpen = false; dialogChanged() }
        function forceCloseDialog() { dialogOpen = false; dialogChanged() }
        function runEditDryRun() {}
        function submitDialog() {}
    }

    Component {
        id: formComponent
        GroupFormDialog {
            anchors.fill: parent
            opsVm: fakeOpsVm
        }
    }

    TestCase {
        name: "GroupFormDialogContrast"
        when: windowShown

        function channelLum(v) {
            return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
        }

        function relLum(c) {
            return 0.2126 * channelLum(c.r) + 0.7152 * channelLum(c.g) + 0.0722 * channelLum(c.b)
        }

        function contrastRatio(c1, c2) {
            let l1 = Math.max(relLum(c1), relLum(c2))
            let l2 = Math.min(relLum(c1), relLum(c2))
            return (l1 + 0.05) / (l2 + 0.05)
        }

        function test_inputs_keep_high_contrast_under_dark_palette_and_sync_edit_reload() {
            fakeOpsVm.dialogOpen = true
            fakeOpsVm.dialogMode = "create"
            fakeOpsVm.draftName = ""
            fakeOpsVm.draftDtuPort = ""
            fakeOpsVm.draftGcsProtocol = "tcp"
            fakeOpsVm.draftGcsPort = ""
            fakeOpsVm.fieldErrors = ({})

            let dlg = createTemporaryObject(formComponent, root)
            verify(!!dlg, "GroupFormDialog created")
            waitForRendering(dlg)

            let nameField = findChild(dlg, "groupNameInput")
            let dtuField = findChild(dlg, "dtuPortInput")
            let gcsField = findChild(dlg, "gcsPortInput")
            verify(!!nameField && !!dtuField && !!gcsField)

            let fields = [nameField, dtuField, gcsField]
            for (let i = 0; i < fields.length; i++) {
                let f = fields[i]
                let bgColor = f.background.color
                let textCr = contrastRatio(f.color, bgColor)
                let selCr = contrastRatio(f.selectedTextColor, f.selectionColor)
                let phCr = contrastRatio(f.placeholderTextColor, bgColor)

                verify(textCr >= 7.0, f.objectName + " text contrast too low: " + textCr)
                verify(selCr >= 7.0, f.objectName + " selection contrast too low: " + selCr)
                verify(phCr >= 3.0, f.objectName + " placeholder contrast too low: " + phCr)
                verify(f.color.toString() === Theme.text.toString(), f.objectName + " must use explicit Theme.text")
            }

            // Type via keyboard into name & DTU port (focus -> type -> selectAll -> blur)
            mouseClick(nameField)
            keyClick(Qt.Key_Q)
            keyClick(Qt.Key_A)
            compare(nameField.text, "qa")
            compare(fakeOpsVm.draftName, "qa")

            mouseClick(dtuField)
            keyClick(Qt.Key_3)
            keyClick(Qt.Key_1)
            keyClick(Qt.Key_0)
            keyClick(Qt.Key_6)
            keyClick(Qt.Key_0)
            compare(dtuField.text, "31060")
            compare(fakeOpsVm.draftDtuPort, "31060")

            dtuField.selectAll()
            compare(dtuField.selectedText, "31060")

            // Validation error state turns border to Theme.bad while preserving high text contrast
            fakeOpsVm.fieldErrors = ({ dtu_port: "端口冲突" })
            fakeOpsVm.dialogChanged()
            tryCompare(dtuField, "hasError", true)
            compare(dtuField.background.border.color.toString(), Theme.bad.toString())
            verify(contrastRatio(dtuField.color, dtuField.background.color) >= 7.0)

            // Reopening dialog in edit mode for an existing group must reload fields cleanly (no stale broken binding)
            fakeOpsVm.dialogOpen = false
            fakeOpsVm.dialogChanged()
            fakeOpsVm.dialogMode = "edit"
            fakeOpsVm.draftName = "一号机"
            fakeOpsVm.draftDtuPort = "5760"
            fakeOpsVm.draftGcsPort = "14552"
            fakeOpsVm.fieldErrors = ({})
            fakeOpsVm.dialogOpen = true
            fakeOpsVm.dialogChanged()

            tryCompare(nameField, "text", "一号机")
            tryCompare(dtuField, "text", "5760")
            tryCompare(gcsField, "text", "14552")
        }
    }
}
