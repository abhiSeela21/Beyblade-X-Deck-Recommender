import json

from app import cli


def test_schema_export_creates_parent_directories_without_database_access(tmp_path, monkeypatch):
    output = tmp_path / "nested" / "snapshot.schema.json"
    monkeypatch.setattr("sys.argv", ["scout", "snapshot-schema", str(output)])

    def no_database():
        raise AssertionError("Schema export should work offline, before database setup.")

    monkeypatch.setattr(cli, "make_session_factory", no_database)
    cli.main()
    assert "reuse_basis" in json.loads(output.read_text())["properties"]
