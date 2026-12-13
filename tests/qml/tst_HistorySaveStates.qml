import QtQuick
import QtTest
import "../../src/flightlink_desktop/qml/pages"

Item {
    id: root
    width: 1100
    height: 760

    ListModel {
        id: mockSessions
        ListElement {
            sessionId: "sess_active"
            groupId: "grp_1"
            sessionStatus: "active"
            statusLabel: "进行中"
            closeReason: "—"
            timeRange: "2026-11-30 11:00:00 至 —"
            expiresAt: "—"
            sysidText: "SYSID 1"
            expanded: false
            localStatus: "in_progress"
            localStatusLabel: "会话进行中"
            localStatusTone: "idle"
            localDetail: "切片封存后将自动保存到本机文档目录"
            showRetryAction: false
            activeSource: "router"
            entriesLoading: false
            entriesHasMore: false
            entriesText: ""
            entriesCount: 0
            entriesError: ""
            lastLogAt: "—"
            hasGaps: false
            hasMissingSources: false
        }
        ListElement {
            sessionId: "sess_saved"
            groupId: "grp_1"
            sessionStatus: "sealed"
            statusLabel: "已封存"
            closeReason: "Router 已停止"
            timeRange: "2026-11-27 10:00:00 至 2026-11-27 10:25:00"
            expiresAt: "2026-12-11 10:25:00"
            sysidText: "SYSID 1"
            expanded: false
            localStatus: "saved"
            localStatusLabel: "已自动保存"
            localStatusTone: "ok"
            localDetail: ""
            showRetryAction: false
            activeSource: "router"
            entriesLoading: false
            entriesHasMore: false
            entriesText: ""
            entriesCount: 0
            entriesError: ""
            lastLogAt: "—"
            hasGaps: false
            hasMissingSources: false
        }
        ListElement {
            sessionId: "sess_gap"
            groupId: "grp_1"
            sessionStatus: "sealed"
            statusLabel: "已封存"
            closeReason: "Router 已停止"
            timeRange: "2026-11-27 09:00:00 至 2026-11-27 09:15:00"
            expiresAt: "2026-12-11 09:15:00"
            sysidText: "SYSID 1"
            expanded: false
            localStatus: "saved_with_source_gaps"
            localStatusLabel: "已保存（云端缺源）"
            localStatusTone: "warn"
            localDetail: "云端缺少或仅含部分来源：mavproxy（mavproxy_not_running）"
            showRetryAction: false
            activeSource: "router"
            entriesLoading: false
            entriesHasMore: false
            entriesText: ""
            entriesCount: 0
            entriesError: ""
            lastLogAt: "—"
            hasGaps: false
            hasMissingSources: false
        }
        ListElement {
            sessionId: "sess_fail"
            groupId: "grp_1"
            sessionStatus: "sealed"
            statusLabel: "已封存"
            closeReason: "Router 已停止"
            timeRange: "2026-11-27 08:00:00 至 2026-11-27 08:10:00"
            expiresAt: "2026-12-11 08:10:00"
            sysidText: "SYSID 1"
            expanded: false
            localStatus: "failed"
            localStatusLabel: "本机保存失败"
            localStatusTone: "bad"
            localDetail: "下载 mavproxy.log 时网络中断，请恢复后重试"
            showRetryAction: true
            activeSource: "router"
            entriesLoading: false
            entriesHasMore: false
            entriesText: ""
            entriesCount: 0
            entriesError: ""
            lastLogAt: "—"
            hasGaps: false
            hasMissingSources: false
        }
    }

    QtObject {
        id: fakeWorkspace
        property var archiveSessionsModel: mockSessions
        property var historyGroupMeta: ({
            groupId: "grp_1",
            nameSnapshot: "一号机",
            dtuPort: 5760,
            gcsProtocol: "TCP",
            gcsPort: 14552,
            deleted: false
        })
        property string lastRetrySessionId: ""
        property string lastDeletedGroupId: ""
        property string lastDeletedSessionId: ""
        function navigate(t) {}
        function toggleHistorySlice(sid) {}
        function selectHistorySliceSource(sid, src) {}
        function loadMoreSliceEntries(sid) {}
        function requestManualArchiveRetry(sid) { lastRetrySessionId = sid }
        function requestDeleteLocalArchiveSession(gid, sid) { lastDeletedGroupId = gid; lastDeletedSessionId = sid }
    }

    Component {
        id: historyDetailComp
        HistoryDetailPage {
            width: root.width
            height: root.height
            workspaceVm: fakeWorkspace
        }
    }

    TestCase {
        name: "HistorySaveStates"
        when: windowShown

        function test_retry_button_only_visible_for_failed_and_hidden_for_saved_and_source_gaps() {
            fakeWorkspace.lastRetrySessionId = ""
            let page = createTemporaryObject(historyDetailComp, root)
            verify(!!page, "Component exists")
            waitForRendering(page)

            let savedRetry = findChild(page, "retrySliceDownloadBtn_sess_saved")
            let gapRetry = findChild(page, "retrySliceDownloadBtn_sess_gap")
            let failRetry = findChild(page, "retrySliceDownloadBtn_sess_fail")

            verify(!!savedRetry, "Object exists")
            verify(!!gapRetry, "Object exists")
            verify(!!failRetry, "Object exists")

            // saved & saved_with_source_gaps MUST NOT show download/retry button
            compare(savedRetry.visible, false)
            compare(gapRetry.visible, false)
            // failed shows 「重新下载日志」 and triggers manual retry for exact slice
            compare(failRetry.visible, true)
            mouseClick(failRetry)
            tryCompare(fakeWorkspace, "lastRetrySessionId", "sess_fail")

            // Local-only delete button: hidden for active slice, visible for sealed slice, confirms locally
            let activeDel = findChild(page, "deleteLocalSliceBtn_sess_active")
            let savedDel = findChild(page, "deleteLocalSliceBtn_sess_saved")
            verify(!!activeDel && !!savedDel)
            compare(activeDel.visible, false)
            compare(savedDel.visible, true)

            mouseClick(savedDel)
            let confirmDlg = findChild(page, "confirmDeleteLocalSliceDialog")
            let confirmBtn = findChild(page, "confirmDeleteLocalSliceBtn")
            verify(!!confirmDlg && !!confirmBtn)
            tryCompare(confirmDlg, "visible", true)
            mouseClick(confirmBtn)
            tryCompare(fakeWorkspace, "lastDeletedSessionId", "sess_saved")
            compare(fakeWorkspace.lastDeletedGroupId, "grp_1")
            compare(confirmDlg.visible, false)
        }
    }
}
