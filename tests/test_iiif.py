"""Tests for radici.providers.iiif (no network: fake client + fixtures)."""
import io
import json
import random
from pathlib import Path

import pytest
from PIL import Image

from radici.http import HttpError
from radici.providers import iiif

FIXTURES = Path(__file__).parent / "fixtures"
SERVICE_1 = "https://iiif-antenati.cultura.gov.it/iiif/2/wl9eXmD"


def noisy_jpeg(size=(120, 90), seed=1) -> bytes:
    rng = random.Random(seed)
    image = Image.frombytes("RGB", size, bytes(rng.randrange(256) for _ in range(size[0] * size[1] * 3)))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    data = buffer.getvalue()
    assert len(data) > iiif.MIN_VALID_BYTES
    return data


class FakeClient:
    """Serves bytes from a dict; unknown URLs raise HttpError(404)."""

    def __init__(self, responses: dict[str, bytes], min_interval: float = 0.0):
        self.responses = responses
        self.min_interval = min_interval
        self.calls: list[str] = []

    def get_bytes(self, url, use_cache=True):
        self.calls.append(url)
        if url not in self.responses:
            raise HttpError(url, 404, "not found")
        return self.responses[url]

    def get_text(self, url, use_cache=True):
        return self.get_bytes(url, use_cache).decode("utf-8")

    def get_json(self, url, use_cache=True):
        return json.loads(self.get_bytes(url, use_cache))


def test_load_manifest_v2():
    manifest = iiif.load_manifest(FIXTURES / "antenati_manifest_v2.json")
    assert manifest.version == 2
    assert manifest.title.endswith("Carignano > 1810-1811")
    assert manifest.metadata["Tipologia"] == "Nati"
    assert len(manifest.canvases) == 3
    first = manifest.canvases[0]
    assert first.label == "pag. 1"
    assert first.image_service == SERVICE_1
    assert first.id.endswith("/wl9eXmD")
    assert (first.width, first.height) == (1000, 1000)
    assert iiif.register_name(manifest) == "Carignano_Nati_1810-1811"


def test_load_manifest_v3():
    manifest = iiif.load_manifest(FIXTURES / "iiif_v3_manifest.json")
    assert manifest.version == 3
    assert manifest.title == "Registro parrocchiale di esempio 1790"
    assert manifest.metadata == {"Type": "Baptisms", "Date": "1790"}
    assert [c.label for c in manifest.canvases] == ["f. 1", "f. 2"]
    assert manifest.canvases[0].image_service == "https://example.org/images/img1"
    assert (manifest.canvases[0].width, manifest.canvases[0].height) == (2000, 3000)
    assert manifest.manifest_url == "https://example.org/iiif/book1/manifest"


def test_load_manifest_rejects_other_json(tmp_path):
    path = tmp_path / "x.json"
    path.write_text('{"hello": 1}')
    with pytest.raises(iiif.IiifError):
        iiif.load_manifest(path)
    with pytest.raises(iiif.IiifError):
        iiif.load_manifest(tmp_path / "missing.json")


def test_load_manifest_from_url():
    data = (FIXTURES / "iiif_v3_manifest.json").read_bytes()
    url = "https://example.org/iiif/book1/manifest"
    manifest = iiif.load_manifest(url, FakeClient({url: data}))
    assert len(manifest.canvases) == 2 and manifest.manifest_url == url


def test_fetch_register_antenati_page_with_fallback_and_resume(tmp_path):
    page_url = "https://antenati.cultura.gov.it/ark:/12657/an_ua15425066"
    manifest_url = "https://dam-antenati.cultura.gov.it/antenati/containers/w9Xx3Py/manifest"
    services = [json.loads((FIXTURES / "antenati_manifest_v2.json").read_text())["sequences"][0]["canvases"][i]["images"][0]["resource"]["service"]["@id"] for i in range(3)]
    responses = {
        page_url: (FIXTURES / "antenati_register_page.html").read_bytes(),
        manifest_url: (FIXTURES / "antenati_manifest_v2.json").read_bytes(),
        services[0] + "/full/full/0/default.jpg": noisy_jpeg(seed=1),
        # page 2: full/full fails (404), full/max works
        services[1] + "/full/max/0/default.jpg": noisy_jpeg((200, 100), seed=2),
        # page 3: nothing available
    }
    client = FakeClient(responses)
    out = tmp_path / "reg"
    register = iiif.fetch_register(page_url, out, client, pdf=True)

    assert register["schema"] == "radici/register/1"
    assert register["provider"] == "antenati"
    assert register["source_url"] == page_url
    assert register["manifest_url"] == manifest_url
    assert register["metadata"]["Tipologia"] == "Nati"
    pages = register["pages"]
    assert [p["n"] for p in pages] == [1, 2, 3]
    assert pages[0]["file"] == "images/p001.jpg" and (out / "images/p001.jpg").exists()
    assert pages[1]["file"] == "images/p002.jpg"
    assert "file" not in pages[2]  # download failed
    assert (pages[0]["width"], pages[0]["height"]) == (120, 90)  # real size from the file
    assert (pages[1]["width"], pages[1]["height"]) == (200, 100)
    assert pages[0]["image_service"] == services[0]
    assert pages[0]["label"] == "pag. 1"
    assert json.loads((out / "register.json").read_text()) == register
    pdf_path = out / "reg.pdf"
    assert pdf_path.read_bytes().startswith(b"%PDF")

    # resume: present files are not requested again, only page 3 is retried
    client.calls.clear()
    iiif.fetch_register(page_url, out, client)
    image_calls = [c for c in client.calls if "/default.jpg" in c]
    assert all(services[2] in c for c in image_calls) and image_calls


def test_fetch_register_v3_prefers_max_and_page_range(tmp_path):
    manifest_url = "https://example.org/iiif/book1/manifest"
    responses = {
        manifest_url: (FIXTURES / "iiif_v3_manifest.json").read_bytes(),
        "https://example.org/images/img2/full/max/0/default.jpg": noisy_jpeg(seed=3),
    }
    client = FakeClient(responses)
    register = iiif.fetch_register(manifest_url, tmp_path / "book", client, first=2, last=2)
    assert register["provider"] == "iiif"
    assert client.calls[-1] == "https://example.org/images/img2/full/max/0/default.jpg"
    assert not any("img1" in c for c in client.calls)
    assert "file" not in register["pages"][0] and register["pages"][1]["file"] == "images/p002.jpg"


def test_fetch_register_from_local_manifest_and_bad_range(tmp_path):
    client = FakeClient({SERVICE_1 + "/full/full/0/default.jpg": noisy_jpeg()})
    register = iiif.fetch_register(FIXTURES / "antenati_manifest_v2.json", tmp_path / "r", client, first=1, last=1)
    assert register["provider"] == "antenati"  # manifest id is on an Antenati host
    assert register["pages"][0]["file"] == "images/p001.jpg"
    with pytest.raises(iiif.IiifError):
        iiif.fetch_register(FIXTURES / "antenati_manifest_v2.json", tmp_path / "r2", client, first=5, last=9)


def test_cli_fetch_help_registers():
    import argparse

    parser = argparse.ArgumentParser()
    iiif.register(parser.add_subparsers())
    args = parser.parse_args(["fetch", "m.json", "-o", "out", "--pdf", "--first", "2", "--last", "4", "--delay", "1"])
    assert (args.source, args.output, args.pdf, args.first, args.last, args.delay) == ("m.json", "out", True, 2, 4, 1.0)
    assert args.func is iiif._cmd_fetch


def test_image_api_version_overrides_presentation_version(tmp_path):
    manifest_data = {
        "@context": "http://iiif.io/api/presentation/3/context.json",
        "id": "https://example.org/iiif/mixed/manifest",
        "type": "Manifest",
        "label": {"en": ["Mixed v3 presentation with v2 image service"]},
        "items": [
            {
                "id": "https://example.org/canvas/1",
                "type": "Canvas",
                "label": {"none": ["../evil"]},
                "items": [
                    {
                        "id": "https://example.org/page/1",
                        "type": "AnnotationPage",
                        "items": [
                            {
                                "id": "https://example.org/ann/1",
                                "type": "Annotation",
                                "body": {
                                    "id": "https://example.org/img/1/full/full/0/default.jpg",
                                    "type": "Image",
                                    "service": [
                                        {
                                            "id": "https://example.org/img/1",
                                            "type": "ImageService2",
                                            "profile": "http://iiif.io/api/image/2/level2.json",
                                        }
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ],
    }
    manifest_file = tmp_path / "mixed.json"
    manifest_file.write_text(json.dumps(manifest_data), encoding="utf-8")
    url = "https://example.org/img/1/full/full/0/default.jpg"
    client = FakeClient({url: noisy_jpeg()})
    reg = iiif.fetch_register(manifest_file, tmp_path / "out", client)
    assert client.calls == [url]
    assert reg["pages"][0]["file"] == "images/p001.jpg"


def test_invalid_download_leaves_no_junk_and_direct_url_is_distinct(tmp_path):
    manifest_data = {
        "@context": "http://iiif.io/api/presentation/2/context.json",
        "@id": "https://example.org/manifest",
        "@type": "sc:Manifest",
        "label": "Direct URL test",
        "sequences": [
            {
                "canvases": [
                    {
                        "@id": "https://example.org/c/1",
                        "label": "p1",
                        "images": [{"resource": {"@id": "https://example.org/direct1.jpg"}}],
                    },
                    {
                        "@id": "https://example.org/c/2",
                        "label": "p2",
                        "images": [{"resource": {"@id": "https://example.org/direct2.jpg"}}],
                    },
                ]
            }
        ],
    }
    manifest_file = tmp_path / "direct.json"
    manifest_file.write_text(json.dumps(manifest_data), encoding="utf-8")
    client = FakeClient(
        {
            "https://example.org/direct1.jpg": b"not an image" * 2000,
            "https://example.org/direct2.jpg": noisy_jpeg(),
        }
    )
    out = tmp_path / "out"
    reg = iiif.fetch_register(manifest_file, out, client)
    assert "file" not in reg["pages"][0]
    assert not (out / "images/p001.jpg").exists()
    assert not any(p.suffix == ".tmp" for p in (out / "images").iterdir())
    assert reg["pages"][1]["file"] == "images/p002.jpg"
    assert reg["pages"][1]["image_service"] is None
    assert reg["pages"][1]["image_url"] == "https://example.org/direct2.jpg"
