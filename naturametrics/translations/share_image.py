"""Interface text of the "download image" block, the same on the four pages.

Each page's ``translations/__init__.py`` adds these keys to its own table, so the block reads them
from ``State.tr`` like everything else. The words inside the pictures are in
``services/share_image.py``.
"""

from __future__ import annotations

SHARE_PT = {
    "share_title": "Imagem para enviar",
    "share_desc": "Uma imagem com o lugar, o mapa, os números, a fonte e o endereço deste resultado.",
    "share_shape_label": "Formato da imagem",
    "share_shape_phone": "Em pé, para celular",
    "share_shape_link": "Deitada, para página ou link",
    "share_button": "Baixar imagem",
    "share_map_button": "Baixar só o mapa",
    "share_busy": "Montando a imagem. Pode levar meio minuto.",
    "share_failed": "Não foi possível montar a imagem agora. Tente de novo.",
    "share_waiting": "Espere a análise terminar.",
    "share_no_cover": "Sem mapa de cobertura da terra neste lugar, não há imagem.",
    "share_point_only": "A imagem mostra um ponto. Volte para um só ponto para baixar.",
}

SHARE_EN = {
    "share_title": "Image to send",
    "share_desc": "One image with the place, the map, the numbers, the source and the address of this result.",
    "share_shape_label": "Image format",
    "share_shape_phone": "Tall, for a phone",
    "share_shape_link": "Wide, for a page or a link",
    "share_button": "Download image",
    "share_map_button": "Download only the map",
    "share_busy": "Making the image. It can take half a minute.",
    "share_failed": "The image could not be made now. Try again.",
    "share_waiting": "Wait for the analysis to finish.",
    "share_no_cover": "There is no land-cover map for this place, so there is no image.",
    "share_point_only": "The image shows one point. Go back to a single point to download it.",
}
