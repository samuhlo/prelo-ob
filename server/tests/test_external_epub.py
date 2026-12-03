"""EPUB sent to the Kobo from any computer: named as its author named it, titled as its package says."""
import io
import zipfile

import pytest

from margen.kobo import epub_title, upload_name


def book(opf, rootfile="OEBPS/content.opf"):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
        archive.writestr("META-INF/container.xml", f'<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                         f'<rootfiles><rootfile full-path="{rootfile}" media-type="application/oebps-package+xml"/></rootfiles></container>')
        if opf is not None:
            archive.writestr(rootfile, opf)
    return output.getvalue()


OPF = ('<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
       '<dc:title>  MP5161 · Recursos de\n computación en la nube </dc:title><dc:title>Subtítulo</dc:title></metadata></package>')


def test_the_title_comes_from_the_package():
    assert epub_title(book(OPF)) == "MP5161 · Recursos de computación en la nube"


@pytest.mark.parametrize("opf, rootfile", [
    (None, "OEBPS/content.opf"),
    ("<package", "OEBPS/content.opf"),
    ('<package xmlns="http://www.idpf.org/2007/opf"><metadata/></package>', "OEBPS/content.opf"),
    (OPF, "../fuera.opf"),
])
def test_a_book_without_a_readable_title_has_none(opf, rootfile):
    assert epub_title(book(opf, rootfile)) == ""


def test_an_external_entity_is_never_read():
    hostile = ('<?xml version="1.0"?><!DOCTYPE p [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
               '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>&x;</dc:title></metadata></package>')
    assert "root:" not in epub_title(book(hostile))


@pytest.mark.parametrize("filename, name", [
    ("MP5161 · Recursos de computación en la nube · Repaso.kepub.epub", "MP5161 · Recursos de computación en la nube · Repaso.kepub.epub"),
    ("Cómo «leer» — apuntes.epub", "Cómo «leer» — apuntes.epub"),
    ('a:b*c?"d"<e>|f.epub', "a_b_c_d_e_f.epub"),
    ("C:\\Users\\x\\Libro.EPUB", "Libro.epub"),
    ("..epub", "libro.epub"),
    ("Cafe\u0301.epub", "Café.epub"),
])
def test_the_file_keeps_its_unicode_name_and_loses_only_what_the_reader_cannot_store(filename, name):
    assert upload_name(filename) == name


def test_prelo_names_stay_reserved():
    with pytest.raises(ValueError, match="reservado"):
        upload_name("margen-libro.epub")


def test_an_upload_from_any_computer_keeps_its_name_and_shows_its_title(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from margen.app import app
    token = "external-" + "x" * 32
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path))
    monkeypatch.setenv("MARGEN_TOKEN", token)
    client, auth = TestClient(app), {"Authorization": "Bearer " + token}
    assert client.post("/v1/device/inventory", headers=auth, json={"device": "SYNTHETIC-SERIAL", "books": []}).status_code == 200
    data = book(OPF)
    response = client.post("/v1/kobo/uploads", headers={**auth, "Content-Type": "application/epub+zip"},
                           params={"filename": "MP5161 · Repaso.epub", "device": "SYNTHETIC-SERIAL"}, content=data)
    assert response.status_code == 200, response.text
    assert (response.json()["path"], response.json()["title"]) == ("MP5161 · Repaso.epub", "MP5161 · Recursos de computación en la nube")
