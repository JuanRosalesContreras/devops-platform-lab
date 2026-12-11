import json

import pytest

from ai_diagnostics import collector as c


def mock_pod(restarts=0):

    return {
        "metadata": {
            "name": "DEMO_PRIVATE_POD",
            "uid": "DEMO_PRIVATE_UID",
            "annotations": {
                "secret": "DEMO_PRIVATE_ANNOTATION"
            }
        },
        "status": {
            "phase": "Running",
            "podIP": "10.10.10.20",
            "conditions": [{
                "type": "Ready",
                "status": "True"
            }],
            "containerStatuses": [{
                "name": "api",
                "ready": True,
                "restartCount": restarts
            }]
        }
    }


def install_mock(
    monkeypatch,
    pods=None,
    identity=c.IDENTITY,
    logs_fail=False,
    events_fail=False
):

    calls = []

    if pods is None:
        pods = [mock_pod()]

    def fake_run(command):

        calls.append(command)

        if "whoami" in command:
            return identity

        if "deployment" in command:

            return json.dumps({
                "spec": {
                    "replicas": 1
                },
                "status": {
                    "readyReplicas": 1,
                    "availableReplicas": 1,
                    "updatedReplicas": 1
                }
            })

        if "logs" in command:

            if logs_fail:
                raise c.KubernetesError(
                    "Logs unavailable"
                )

            return (
                "password=DEMO_SECRET_123\n"
                'GET /health HTTP/1.1" 200 OK'
            )

        if "events" in command:

            if events_fail:
                raise c.KubernetesError(
                    "Events unavailable"
                )

            return json.dumps({
                "items": [{
                    "reason": "Started",
                    "type": "Normal",
                    "message": "DEMO_SECRET_EVENT"
                }]
            })

        if "pods" in command:
            return json.dumps({"items": pods})

        raise AssertionError(
            "Unexpected Kubernetes command"
        )

    monkeypatch.setattr(
        c,
        "run_command",
        fake_run
    )

    return calls


def test_collect_healthy_workload(monkeypatch):

    install_mock(monkeypatch)

    result = c.collect_workload("/tmp/test-config")

    assert result["pod_count"] == 1

    assert (
        result["deployment"]["desired_replicas"] == 1
    )

    assert result["pods"][0]["ready"] is True

    assert result["pods"][0]["current_logs"][
        "data"
    ]["signals"]["HTTP_2XX"] == 1


def test_raw_data_not_exposed(monkeypatch):

    install_mock(monkeypatch)

    result = c.collect_workload("/tmp/test-config")

    encoded = json.dumps(result)

    for value in [
        "DEMO_PRIVATE_POD",
        "DEMO_PRIVATE_UID",
        "DEMO_PRIVATE_ANNOTATION",
        "DEMO_SECRET_123",
        "DEMO_SECRET_EVENT",
        "10.10.10.20"
    ]:
        assert value not in encoded


def test_wrong_identity_blocked(monkeypatch):

    calls = install_mock(
        monkeypatch,
        identity="admin"
    )

    with pytest.raises(c.KubernetesError):
        c.collect_workload("/tmp/test-config")

    assert len(calls) == 1


def test_previous_logs_when_restarted(monkeypatch):

    calls = install_mock(
        monkeypatch,
        pods=[mock_pod(restarts=2)]
    )

    result = c.collect_workload("/tmp/test-config")

    assert any(
        "--previous" in command
        for command in calls
    )

    assert result["pods"][0][
        "previous_logs"
    ]["available"] is True


def test_previous_logs_skipped_without_restarts(
    monkeypatch
):

    calls = install_mock(monkeypatch)

    result = c.collect_workload("/tmp/test-config")

    assert not any(
        "--previous" in command
        for command in calls
    )

    assert result["pods"][0][
        "previous_logs"
    ]["available"] is False


def test_unavailable_logs_and_events(monkeypatch):

    install_mock(
        monkeypatch,
        logs_fail=True,
        events_fail=True
    )

    result = c.collect_workload("/tmp/test-config")

    pod = result["pods"][0]

    assert pod["current_logs"]["available"] is False
    assert pod["events"]["available"] is False

    assert pod["current_logs"]["data"] is None
    assert pod["events"]["data"] is None


def test_no_matching_pods(monkeypatch):

    install_mock(
        monkeypatch,
        pods=[]
    )

    result = c.collect_workload("/tmp/test-config")

    assert result["pod_count"] == 0
    assert result["pods"] == []


def test_pod_limit(monkeypatch):

    install_mock(
        monkeypatch,
        pods=[mock_pod()] * (c.MAX_PODS + 1)
    )

    with pytest.raises(c.KubernetesError):
        c.collect_workload("/tmp/test-config")


def test_fixed_read_only_commands(monkeypatch):

    calls = install_mock(monkeypatch)

    c.collect_workload("/tmp/test-config")

    for command in calls:

        assert "--kubeconfig=/tmp/test-config" in command
        assert "--context=ai-diagnostics" in command

        assert not any(
            action in command
            for action in [
                "delete",
                "patch",
                "apply",
                "create",
                "exec",
                "secrets"
            ]
        )

        if "whoami" not in command:
            assert "-n" in command

            index = command.index("-n")

            assert command[index + 1] == "helm-dev"
