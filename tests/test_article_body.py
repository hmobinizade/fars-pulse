from bs4 import BeautifulSoup

from farsnews_reader.parse import _article_dom_body


def test_article_body_from_generic_paragraph_layout() -> None:
    html = """
    <html><body>
      <header><p>سربرگ و منوی سایت</p></header>
      <div class="page-wrapper">
        <div class="unrecognized-layout">
          <p>به گزارش خبرگزاری فارس، این پاراگراف نخست متن اصلی خبر است که باید از صفحه استخراج شود.</p>
          <p>در ادامه گزارش، جزئیات بیشتری درباره موضوع خبر و اطلاعات تکمیلی در اختیار مخاطبان قرار می‌گیرد.</p>
          <p>این پاراگراف سوم نیز بخشی از متن اصلی مقاله است و باید با حفظ ترتیب در خروجی قرار بگیرد.</p>
        </div>
        <aside><p>مطالب مرتبط و خبرهای دیگر سایت</p></aside>
        <footer><p>تمامی حقوق این وب‌سایت محفوظ است.</p></footer>
      </div>
    </body></html>
    """
    body = _article_dom_body(BeautifulSoup(html, "lxml"))

    assert body is not None
    assert "پاراگراف نخست متن اصلی خبر" in body
    assert "پاراگراف سوم" in body
    assert body.index("پاراگراف نخست") < body.index("پاراگراف سوم")
    assert "مطالب مرتبط" not in body
    assert "تمامی حقوق" not in body
