from app.schemas.jd_matching import Document


def test_parser_source_location_metadata_is_accepted():
    doc=Document.model_validate({"documentType":"cv","skills":["Python"],
        "sourceSegments":[{"sourceId":"pdf-page-1","text":"Python", "page":1,
                           "location":{"page":1,"block":2},"kind":"paragraph"}],
        "language":"vi","schemaVersion":"2.0"})
    assert doc.source_segments[0].source_id=='pdf-page-1'
