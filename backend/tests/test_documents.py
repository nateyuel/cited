from fastapi.testclient import TestClient

from tests.pdfs import make_pdf


def upload(client: TestClient, data: bytes, name: str = "report.pdf") -> dict[str, object]:
    response = client.post("/documents", files={"file": (name, data, "application/pdf")})
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def test_upload_stores_the_document_and_its_chunks(client: TestClient) -> None:
    data = make_pdf([["First page text."], ["Second page text."]])

    document = upload(client, data)

    assert document["filename"] == "report.pdf"
    assert document["page_count"] == 2
    assert document["chunk_count"] == 2
    chunks = client.get(f"/documents/{document['id']}/chunks").json()
    assert [(c["page"], c["text"]) for c in chunks] == [
        (1, "First page text."),
        (2, "Second page text."),
    ]
    assert len(chunks[0]["bboxes"][0]) == 4


def test_documents_are_listed_newest_first_with_chunk_counts(client: TestClient) -> None:
    upload(client, make_pdf([["Older."]]), "older.pdf")
    upload(client, make_pdf([["Newer."], ["Pages."]]), "newer.pdf")

    listing = client.get("/documents").json()

    assert [(d["filename"], d["chunk_count"]) for d in listing] == [
        ("newer.pdf", 2),
        ("older.pdf", 1),
    ]


def test_upload_rejects_a_file_that_is_not_a_pdf(client: TestClient) -> None:
    response = client.post("/documents", files={"file": ("x.pdf", b"nope", "application/pdf")})

    assert response.status_code == 422
    assert response.json()["detail"] == "not a readable PDF"


def test_upload_rejects_a_pdf_without_text(client: TestClient) -> None:
    response = client.post(
        "/documents", files={"file": ("blank.pdf", make_pdf([[]]), "application/pdf")}
    )

    assert response.status_code == 422
    assert "no extractable text" in response.json()["detail"]


def test_delete_removes_the_document_and_its_chunks(client: TestClient) -> None:
    document = upload(client, make_pdf([["Gone soon."]]))

    assert client.delete(f"/documents/{document['id']}").status_code == 204

    assert client.get("/documents").json() == []
    assert client.get(f"/documents/{document['id']}/chunks").status_code == 404
    assert client.delete(f"/documents/{document['id']}").status_code == 404


def test_the_original_pdf_can_be_downloaded(client: TestClient) -> None:
    data = make_pdf([["Page text."]])
    document = upload(client, data, 'a "quoted" r\u00e9sum\u00e9.pdf')

    response = client.get(f"/documents/{document['id']}/pdf")

    assert response.status_code == 200
    assert response.content == data
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("inline; filename*=UTF-8''a%20")
    assert '"' not in disposition


def test_the_pdf_of_a_missing_document_is_not_found(client: TestClient) -> None:
    assert client.get("/documents/999999/pdf").status_code == 404
