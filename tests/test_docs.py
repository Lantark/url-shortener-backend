import json

from app.main import app
from app.schemas import LinkCreate
from scripts.export_openapi import build_spec, export_docs


def test_docs_cover_routes():
    schema = build_spec()
    assert schema["paths"].keys() == app.openapi()["paths"].keys()
    for path, routes in app.openapi()["paths"].items():
        assert routes.keys() == schema["paths"][path].keys()
        for method, operation in routes.items():
            assert operation["responses"].keys() == schema["paths"][path][method]["responses"].keys()
    post = schema["paths"]["/api/links"]["post"]
    examples = post["requestBody"]["content"]["application/json"]["examples"]
    for item in examples.values():
        LinkCreate.model_validate(item["value"])
    assert "servers" not in app.openapi()


def test_standalone_docs(tmp_path):
    folder = tmp_path / "pages"
    output = export_docs(folder)
    assert json.loads(output.read_text(encoding="utf-8")) == build_spec()
    assert (folder / "index.html").is_file()
    for asset in ("docs.js", "docs.css", "link.svg", "swagger-ui/swagger-ui-bundle.js",
                  "swagger-ui/swagger-ui.css", "swagger-ui/LICENSE"):
        assert (folder / "assets" / asset).is_file()
    assert not list(folder.glob("*.md"))
