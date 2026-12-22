# Types for the only part of qrcode this app uses (ADR-0115).
# types-qrcode is not used because it installs Pillow, which this app never needs.
from qrcode.image.base import BaseImage

def make[ImageT: BaseImage](data: bytes | str, *, image_factory: type[ImageT]) -> ImageT: ...
