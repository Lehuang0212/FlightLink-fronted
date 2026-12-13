"""FlightLink 1.2 regressions, including deliberately reordered worker replies."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication

from flightlink_desktop.api.errors import ApiError
from flightlink_desktop.models.formatters import build_telemetry_cards
from flightlink_desktop.models.workspace_vm import WorkspaceViewModel


class Runner:
    def __init__(self):
        self.pending = []

    def submit(self, work, done):
        self.pending.append((work, done))

    def finish(self, index=0, error=None):
        work, done = self.pending.pop(index)
        done(None if error else work(), error)


@pytest.fixture
def workspace():
    app = QCoreApplication.instance() or QCoreApplication([])
    api, runner = Mock(), Runner()
    vm = WorkspaceViewModel(api, None, runner)
    vm._authenticated = True
    yield vm, api, runner
    vm.stop_polling()


def test_rates_and_reliability():
    t = dict(rx_rate_kbps=8, tx_rate_kbps=0, rate_source="counters",
             packets_lost=10, packets_received=10, packet_loss_pct=50)
    cards = build_telemetry_cards(t, 42)
    assert cards[9]["value"] == "1.00 KB/s"
    assert cards[10]["value"] == "0.00 KB/s"
    assert cards[11]["tone"] == "default"
    assert build_telemetry_cards(dict(t, loss_reliable=True), 42)[11]["tone"] == "warn"


def test_offline_and_legacy(workspace):
    vm, _, _ = workspace
    vm._legacy = True
    data = dict(fc_state="offline", router={"state": "running"}, sysid=7,
                telemetry=dict(armed=False, tx_rate_kbps=40, rx_rate_kbps=8))
    vm._apply_group_detail(data, None)
    assert all(c["empty"] for c in vm.detailTelemetryCards)
    vm._apply_group_detail(dict(data, fc_state="online"), None)
    assert vm.detailTelemetryCards[10]["value"] == "—"
    assert "旧版" in vm.detailTelemetryNote


def test_clear_race_filter_retry_and_expiry(workspace):
    vm, api, runner = workspace
    model = vm.liveLogsModel
    vm.navigate("logs")
    api.query_live_logs.return_value = dict(items=[dict(event_id="old")], next_cursor="old")
    runner.finish()
    assert api.query_live_logs.call_args.kwargs["mode"] == "latest"
    assert model.count == 1
    vm.pollLiveLogs()
    model.clearLocalDisplay()
    assert model.count == 0
    runner.finish()
    assert model.count == 0
    runner.finish(error=RuntimeError("timeout"))
    assert "清屏同步待重试" in vm.liveLogsError
    vm.pollLiveLogs()
    api.query_live_logs.return_value = dict(items=[], next_cursor="floor")
    runner.finish()
    assert api.query_live_logs.call_args.kwargs["mode"] == "tail"
    vm.setLiveLogsFilter("g", "router", "all", "")
    api.query_live_logs.return_value = dict(items=[dict(event_id="new")]*2, next_cursor="after")
    runner.finish()
    assert api.query_live_logs.call_args.kwargs["cursor"] == "floor"
    assert model.count == 1
    vm.pollLiveLogs()
    runner.finish(error=ApiError(410, "CURSOR_EXPIRED", "expired"))
    api.query_live_logs.return_value = dict(items=[], next_cursor="tail2")
    if not runner.pending:
        vm.pollLiveLogs()
    runner.finish()
    assert api.query_live_logs.call_args.kwargs["mode"] == "tail"
    assert model.cursor == "tail2"


def test_round_change_rejects_delayed_logs(workspace):
    vm, api, runner = workspace
    vm.openGroupDetail("g")
    data = dict(group_id="g", router=dict(state="running"), run_id="one")
    api.get_group.return_value = SimpleNamespace(data=data, etag=None)
    runner.finish()
    valid = dict(group_id="g", source="router", run_id="one", event_id="valid")
    api.query_live_logs.return_value = dict(items=[
        valid, dict(event_id="unknown"), dict(valid, event_id="late", run_id="previous"),
        dict(valid, event_id="other", group_id="other"), dict(valid, event_id="wrong", source="mavproxy"),
        dict(event_id="missing-run", group_id="g", source="router"),
    ], next_cursor="a")
    runner.finish()
    assert api.query_live_logs.call_args.kwargs["run_id"] == "one"
    assert vm.detailRouterLogsModel.count == 1
    vm._apply_group_detail(dict(data, run_id="two"), None)
    runner.finish()
    assert vm.detailRouterLogsModel.count == vm.detailMavproxyLogsModel.count == 0
    vm._apply_group_detail(dict(data, router=dict(state="stopped"), run_id=None), None)
    assert vm.detailRouterLogsModel.cursor == ""


def test_history_refresh_reconcile_and_page(workspace):
    vm, api, runner = workspace
    vm._local_deleted_sessions.add("gone")
    api.get_archive_group.return_value = {}
    session = dict(group_id="g", session_id="s", status="active")
    hidden = dict(items=[dict(session, session_id="gone")], has_more=True, next_cursor="p2")
    page = dict(items=[session], has_more=False)
    api.list_archive_group_sessions.side_effect = [hidden, page, hidden, page, hidden, page]
    vm.openHistoryGroup("g")
    runner.finish()
    model = vm.archiveSessionsModel
    assert model.count == 1
    vm.toggleHistorySlice("s")
    first = dict(event_id="1", text="first")
    api.get_archive_session_entries.return_value = dict(items=[first], next_cursor="e1")
    runner.finish()
    vm.loadArchiveGroupDetail("g")
    runner.finish()
    api.get_archive_session_entries.return_value = dict(items=[first, dict(event_id="2", text="second")], next_cursor="e2")
    runner.finish()
    assert api.get_archive_session_entries.call_args.kwargs["cursor"] == "e1"
    assert model.data(model.index(0), model.EntriesCountRole) == 2
    session.update(status="sealed", has_gaps=True)
    vm.loadArchiveGroupDetail("g")
    runner.finish()
    runner.finish()
    assert api.get_archive_session_entries.call_args.kwargs["cursor"] == ""
    model.update_local_states({"s": {"local_status": "saved"}})
    assert model.data(model.index(0), model.LocalStatusRole) != "saved"


def test_large_backlog_and_route_resume(workspace):
    vm, api, runner = workspace
    logs = [dict(event_id=str(i), text=str(i)) for i in range(20000)]
    api.query_live_logs.side_effect = [
        dict(items=logs[-100:], next_cursor="opaqueA"),
        dict(items=logs[:100], next_cursor="discard", has_more=True),
        dict(items=[dict(event_id="20001", text="new")], next_cursor="opaqueB"),
    ]
    vm.navigate("logs")
    runner.finish()
    model = vm.liveLogsModel
    assert model.data(model.index(0), model.TextRole) == "19900"
    assert model.count == 100
    vm.navigate("groups")
    vm.navigate("logs")
    runner.finish(-1)
    assert model.cursor == "opaqueB" and model.count == 101
    assert api.query_live_logs.call_args.kwargs["cursor"] == "opaqueA"
    assert api.query_live_logs.call_args.kwargs["mode"] == "latest"
    assert "跳过" in vm.toastMessage
    vm.setWindowVisible(False)
    assert not vm._logs_timer.isActive()
    vm.setWindowVisible(True)
    assert vm._logs_timer.isActive()


def test_history_35_sessions_two_body_pages_and_late_reply(workspace):
    vm, api, runner = workspace
    sessions = [dict(group_id="g", session_id=f"s{i}", status="active",
                     first_observed_at="2026-12-01T00:00:00Z") for i in range(35)]
    api.get_archive_group.return_value = {}
    api.list_archive_group_sessions.side_effect = [
        dict(items=sessions[:30], next_cursor="more", has_more=True),
        dict(items=sessions[30:], has_more=False),
        dict(items=[dict(sessions[0], group_id="new")], has_more=False),
    ]
    vm.openHistoryGroup("g")
    runner.finish()
    model = vm.archiveSessionsModel
    assert model.count == 30 and vm.historyHasMore
    vm.loadMoreHistorySessions()
    runner.finish()
    assert model.count == 35 and not vm.historyHasMore
    assert api.list_archive_group_sessions.call_args.kwargs["cursor"] == "more"
    entries = [dict(event_id=str(i), text=f"event{i}") for i in range(201)]
    api.get_archive_session_entries.side_effect = [
        dict(items=entries[:200], next_cursor="body", has_more=True),
        dict(items=entries[199:], next_cursor="end", has_more=False),
        dict(items=entries[:1], next_cursor="old"),
    ]
    vm.toggleHistorySlice("s0")
    runner.finish()
    vm.loadMoreSliceEntries("s0")
    runner.finish()
    assert model.data(model.index(0), model.EntriesCountRole) == 201
    assert api.get_archive_session_entries.call_args.kwargs["cursor"] == "body"
    vm.selectHistorySliceSource("s0", "mavproxy")
    vm.openHistoryGroup("new")
    runner.finish(1)
    runner.finish()
    assert not model.is_expanded("s0")
    assert not model.has_entries_loaded("s0", "mavproxy")
    assert not model.has_entries_loaded("s0", "router")


def test_sealing_replaces_inflight_and_revision_change_invalidates(workspace):
    vm, api, runner = workspace
    api.get_archive_group.return_value = {}
    row = dict(session_id="s", group_id="g", status="active")
    api.list_archive_group_sessions.return_value = dict(items=[row])
    vm.openHistoryGroup("g")
    runner.finish()
    vm.toggleHistorySlice("s")
    row["status"] = "sealing"
    vm.refreshHistory()
    runner.finish(1)
    model = vm.archiveSessionsModel
    assert "进行中" not in model.data(model.index(0), model.LocalStatusLabelRole)
    api.get_archive_session_entries.return_value = dict(items=[dict(event_id="old", text="old")])
    runner.finish()
    assert not model.has_entries_loaded("s", "router")
    runner.finish(error=RuntimeError("body timeout"))
    assert "timeout" in model.data(model.index(0), model.EntriesErrorRole)
    assert not vm.historyError
    row.update(status="sealed", files=[dict(source="router", sha256="one", line_count=1)])
    vm.refreshHistory()
    runner.finish()
    runner.finish()
    vm.refreshHistory()
    runner.finish()
    assert not runner.pending
    row["files"][0]["sha256"] = "two"
    vm.refreshHistory()
    runner.finish()
    api.get_archive_session_entries.return_value = dict(items=[dict(event_id="new", text="new")])
    runner.finish()
    assert "new" in model.data(model.index(0), model.EntriesTextRole)
    assert "old" not in model.data(model.index(0), model.EntriesTextRole)


def test_upgrade_preserves_cursor_tombstones_and_marks_gaps(tmp_path):
    import sqlite3
    from flightlink_desktop.archive.sync_engine import ARCHIVE_SCHEMA_SQL, ArchiveSyncEngine

    db = tmp_path / "old.sqlite"
    with sqlite3.connect(db) as conn:
        conn.executescript(ARCHIVE_SCHEMA_SQL)
        conn.execute("INSERT INTO sync_cursors(ecs_instance_id,cursor) VALUES ('ecs','old')")
        conn.execute("INSERT INTO local_deleted_groups VALUES ('ecs','deleted','date')")
    conn.close()
    api = Mock()
    engine = ArchiveSyncEngine(api, state_db_path=db, logs_root=tmp_path)
    assert engine.get_instance_cursor("ecs") == "old"
    api.list_archive_changes.return_value = dict(
        retention_seconds=21 * 86400, next_cursor="new",
        items=[dict(session_id="s", group_id="g", files=[], gaps=[{"reason": "journal_gap"}]),
               dict(session_id="gone", group_id="deleted", files=[])])
    engine.sync_once(ecs_instance_id="ecs", expected_epoch=1)
    snap = engine.get_instance_snapshot("ecs")
    assert snap["retention_seconds"] == 21 * 86400
    assert snap["session_states"]["s"]["local_status"] != "saved"
    assert snap["saved_count"] == 0 and snap["incomplete_count"] == 1
    assert "gone" not in snap["session_states"]
    assert engine.get_instance_cursor("ecs") == "new"


def test_project_and_resource_versions_agree():
    from pathlib import Path
    from runpy import run_path
    from flightlink_desktop import __version__

    root = Path(__file__).resolve().parents[1]
    validate = run_path(str(root / "scripts" / "release_version.py"))["checked_version"]
    assert validate(root) == __version__
    assert "AppId={{7F4D1B82-2C9E-4C19-9A61-0C4E2E7A1001}" in (
        root / "packaging" / "flightlink_installer.iss").read_text("utf-8")


@pytest.mark.parametrize("source,rx_label,tx_label", [
    ("loopback", "回环", ""),
    ("conntrack_udp", "估算", "估算"),
    ("conntrack_udp+ss_tcp", "估算", "TCP"),
    ("loopback+conntrack_udp", "回环", "估算"),
    ("loopback+ss_tcp", "回环", "TCP"),
])
def test_directional_rate_source(workspace, source, rx_label, tx_label):
    vm, _, _ = workspace
    vm._apply_group_detail(dict(router=dict(state="running"), run_id="1", fc_state="online", stale=False,
                                telemetry=dict(rx_rate_kbps=8, tx_rate_kbps=8, rate_source=source, stale=False)), None)
    rx, tx = vm.detailTelemetryCards[9:11]
    assert rx_label in rx["sub"]
    assert tx_label in tx["sub"]
    assert vm.detailRxTraffic
    assert vm.detailTxTraffic == bool(tx_label)
    if not tx_label:
        assert tx["value"] == "—"
    vm._apply_group_detail(dict(vm._detail_raw, stale=True), None)
    assert not vm.detailRxTraffic and not vm.detailTxTraffic


@pytest.mark.parametrize("version", ["1.2.0", "1.3.0", "", "unknown"])
def test_no_group_only_fallback_on_unconfirmed_run(workspace, version):
    vm, api, runner = workspace
    api.server_version = version
    vm.onSessionStarted(1, "ecs", "https://example.invalid")
    vm.openGroupDetail("g")
    api.get_group.return_value = SimpleNamespace(data=dict(group_id="g", router=dict(state="running")), etag=None)
    runner.finish(1)
    assert len(runner.pending) == 1  # Only the overview request.
    assert not vm.legacyServer
    assert "旧版" not in vm.detailTelemetryNote
    for invalid in (None, "", "  ", 123):
        vm._apply_group_detail(dict(vm._detail_raw, run_id=invalid), None)
        vm._poll_detail_logs()
        assert len(runner.pending) == 1


def test_logout_drops_global_query_and_clear_watermark(workspace):
    vm, api, runner = workspace
    vm.setLiveLogsFilter("sensitive-group", "router", "WARN", "sensitive-query")
    vm.liveLogsModel.clearLocalDisplay()
    vm.onSessionEnded(2, "logout")
    api.server_version = "1.2.0"
    vm.onSessionStarted(3, "other", "https://new.invalid")
    vm.navigate("logs")
    api.query_live_logs.return_value = dict(items=[], next_cursor="new")
    runner.finish(-1)
    query = api.query_live_logs.call_args.kwargs
    assert query["q"] == query["group_id"] == query["cursor"] == ""
    assert query["level"] == query["source"] == "all"
    assert query["mode"] == "latest"


def test_new_session_does_not_push_expanded_row_out_on_refresh(workspace):
    vm, api, runner = workspace
    api.get_archive_group.return_value = {}
    rows = [dict(session_id=f"s{i}", group_id="g", status="active") for i in range(30)]
    api.list_archive_group_sessions.side_effect = [
        dict(items=rows, has_more=True, next_cursor="old"),
        dict(items=[dict(rows[0], session_id="new"), *rows[:-1]], has_more=True, next_cursor="shifted"),
        dict(items=rows[-1:], has_more=False),
    ]
    vm.openHistoryGroup("g")
    runner.finish()
    api.get_archive_session_entries.return_value = dict(items=[], next_cursor="body")
    vm.toggleHistorySlice("s29")
    runner.finish()
    vm.refreshHistory()
    runner.finish()
    model = vm.archiveSessionsModel
    assert model.count == 31
    assert model.data(model.index(30), model.ExpandedRole)
    runner.finish()
    assert api.get_archive_session_entries.call_args.kwargs["cursor"] == "body"


def test_sealed_body_revision_alone_invalidates_cache(workspace):
    vm, api, runner = workspace
    api.get_archive_group.return_value = {}
    file = dict(source="router", line_count=1, content_revision=1)
    api.list_archive_group_sessions.return_value = dict(
        items=[dict(session_id="s", group_id="g", status="sealed", files=[file])])
    vm.openHistoryGroup("g")
    runner.finish()
    vm.toggleHistorySlice("s")
    api.get_archive_session_entries.return_value = dict(items=[dict(event_id="a", text="one")], next_cursor="tip")
    runner.finish()
    file["content_revision"] = 2
    vm.refreshHistory()
    runner.finish()
    assert runner.pending
    api.get_archive_session_entries.return_value = dict(items=[dict(event_id="a", text="two")], next_cursor="tip")
    runner.finish()
    assert api.get_archive_session_entries.call_args.kwargs["cursor"] == ""
    model = vm.archiveSessionsModel
    assert "two" in model.data(model.index(0), model.EntriesTextRole)
