from farsnews_reader.dates import to_tehran_iso


def test_unix_matches_known_article_timestamp() -> None:
    # datePublished 2026-12-12T06:41:34.000Z from a live NewsArticle
    iso = to_tehran_iso(1797057694)
    assert iso == "2026-12-12T10:11:34+03:30"


def test_zulu_string() -> None:
    iso = to_tehran_iso("2026-12-12T06:41:34.000Z")
    assert iso == "2026-12-12T10:11:34+03:30"


def test_missing_stays_none() -> None:
    assert to_tehran_iso(None) is None
    assert to_tehran_iso("") is None
    assert to_tehran_iso("not-a-date") is None
