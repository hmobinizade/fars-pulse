from farsnews_reader.parse import trends_from_html


def test_trending_topics_from_topic_links() -> None:
    html = """
    <html><body>
      <section class="hot-topics">
        <a href="/topic/12345/iran">ایران ۱۲۳ خبر</a>
        <a href="/topic/67890/football">فوتبال</a>
      </section>
    </body></html>
    """
    topics = trends_from_html(html)

    assert len(topics) == 2
    assert topics[0].word == "ایران"
    assert topics[0].count == 123
    assert topics[0].topic_id == "12345"
    assert topics[0].url == "https://farsnews.ir/topic/12345/iran"
    assert topics[1].word == "فوتبال"
