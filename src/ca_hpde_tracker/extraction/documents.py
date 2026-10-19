import base64
from io import BytesIO

from bs4 import BeautifulSoup
from PIL import Image

from ..fetch import FetchDocument
from .schemas import ExtractionContext, ImagePart, PreparedDocument


def image_part(image: Image.Image, locator: str, page: int | None = None) -> ImagePart:
    if image.width * image.height > 40_000_000:
        raise ValueError("Image pixel budget exceeded")
    image = image.convert("RGB")
    image.thumbnail((2048, 2048))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return ImagePart(
        data_url="data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode(),
        locator=locator,
        page_number=page,
        width=image.width,
        height=image.height,
    )


def prepare_document(doc: FetchDocument, context: ExtractionContext) -> PreparedDocument:
    text, images, truncated = "", [], False
    if doc.mime == "application/pdf" or doc.content.startswith(b"%PDF"):
        import pypdfium2 as pdfium

        with pdfium.PdfDocument(doc.content) as pdf:
            truncated = len(pdf) > 10
            for number in range(min(len(pdf), 10)):
                page = pdf[number]
                textpage = page.get_textpage()
                page_text = textpage.get_text_range()
                text += f"\n[PDF page {number + 1}]\n{page_text}"
                # Render every selected page, including mixed text/flyer documents.
                width, height = page.get_size()
                bitmap = page.render(scale=min(2, 2048 / max(width, height)))
                images.append(image_part(bitmap.to_pil(), doc.url, number + 1))
                bitmap.close()
                textpage.close()
                page.close()
    elif doc.mime.startswith("image/"):
        with Image.open(BytesIO(doc.content)) as image:
            images.append(image_part(image, doc.url))
    else:
        soup = BeautifulSoup(doc.content, "html.parser")
        for node in soup.select("script, style, nav, footer, header"):
            node.decompose()
        # Retain link/alt evidence lost by plain get_text(). Never follow these here.
        for node in soup.select("a[href]"):
            node.append(f" [link: {node.get('href')}]")
        for node in soup.select("img[alt]"):
            node.replace_with(f" [image: {node.get('alt')}; {node.get('src')}] ")
        text = soup.get_text(" ", strip=True)
    truncated |= len(text) > 24000
    return PreparedDocument(
        text=text[:24000],
        images=images,
        digest=doc.digest,
        fetched_at=doc.fetched_at,
        truncated=truncated,
    )
