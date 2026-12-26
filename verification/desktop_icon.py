"""Generate the desktop and installer resources using the pinned Qt renderer."""
from pathlib import Path
from struct import pack

from PySide6.QtCore import QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QImage

from ui.branding import ICON_SIZES, render_mark


def png(image):
    data = QByteArray()
    stream = QBuffer(data)
    if not stream.open(QIODevice.WriteOnly) or not image.save(stream, "PNG"):
        raise OSError("Could not render the installation artwork")
    return bytes(data)


def bitmap(image):
    """Bottom-up 32-bit DIB and word-padded transparency mask for small icons."""
    size = image.width()
    image = image.convertToFormat(QImage.Format_ARGB32).flipped()
    pixels = bytes(image.constBits())
    mask = bytearray(((size + 31) // 32) * 4 * size)
    stride = len(mask) // size
    for n, alpha in enumerate(pixels[3::4]):
        if alpha == 0:
            row, x = divmod(n, size)
            mask[stride * row + x // 8] |= 128 >> (x % 8)
    return pack("<IiiHHIIiiII", 40, size, 2 * size, 1, 32, 0, len(pixels), 0, 0, 0, 0) + pixels + mask


def resources():
    records = bytearray(pack("<HHH", 0, 1, len(ICON_SIZES)))
    payload = bytearray()
    offset = 6 + 16 * len(ICON_SIZES)
    for size in ICON_SIZES:
        image = render_mark(size)
        data = bitmap(image) if size <= 64 else png(image)
        records.extend(pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    return {"AscendNX.ico": bytes(records + payload), "AscendNX.png": png(render_mark(256))}


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "bat"
    for name, blob in resources().items():
        (target / name).write_bytes(blob)
        print(name, len(blob), "bytes")
