import json
import re

import dashboard
import mock_telemetry


def _embedded(html):
    payload = re.search(r"const DATA = (.*?);\n</script>", html, re.S).group(1)
    return json.loads(payload.replace("<\\/", "</"))


def test_dashboard_from_mock(tmp_path):
    mock_telemetry.main(["--output-dir", str(tmp_path)])
    out = tmp_path / "dashboard.html"
    assert dashboard.main(["--input-dir", str(tmp_path), "--output", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert dashboard.DATA_PLACEHOLDER not in html
    data = _embedded(html)
    assert data["data_source"] == "MOCK"
    assert [s["id"] for s in data["scenarios"]][:4] == [
        "SCN_01_LAN_IDEAL", "SCN_02_4G_TYPICAL", "SCN_03_MOBILE_HOSTILE", "SCN_04_MTU_RESTRICTED"]
    assert len(data["experiments"]) == 8 and len(data["tests"]) == 4
    e = data["experiments"]["EXP_06"]
    assert e["latencies"] == sorted(e["latencies"]) and len(e["latencies"]) == e["ok"]


def test_embedded_text_cannot_close_script_tag():
    html = dashboard.render({"x": "</script><script>alert(1)</script>"})
    assert "</script><script>alert(1)" not in html
    assert _embedded(html) == {"x": "</script><script>alert(1)</script>"}
