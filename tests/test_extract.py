from pathlib import Path
import sys
import json

# Ensure 'src' is on sys.path so we can import the package during tests
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recibos import extract_annotations


def test_extract_annotations_minimal(tmp_path):
    xml = tmp_path / "anno.xml"
    out = tmp_path / "out.json"
    xml.write_text(
        """
<annotations>
  <image name="test.jpg">
    <box label="shop">
      <attribute name="text">Test Shop</attribute>
    </box>
    <box label="item">
      <attribute name="text">Item A</attribute>
    </box>
    <box label="total">
      <attribute name="text">12.34</attribute>
    </box>
    <box label="date_time">
      <attribute name="text">01/02/21 15:04:05</attribute>
    </box>
  </image>
</annotations>
""",
        encoding="utf-8",
    )

    extract_annotations(str(xml), str(out))

    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "test.jpg" in data
    entry = data["test.jpg"]
    assert entry["shop_name"] == "Test Shop"
    assert entry["items"] == ["Item A"]
    assert entry["total_price"] == 12.34
    # date/time parsed to yyyymmdd / HH:MM:SS
    assert entry["date"] == "20210102"
    assert entry["time"] == "15:04:05"
