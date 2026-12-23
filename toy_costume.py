"""
toy_costume.py — 貓咪造型衣（4 款）：鯊魚裝、青蛙裝、恐龍裝、長耳兔裝

放在地上的時候是一件攤平的衣服；貓咪想玩時走過去鑽進去穿上（衣服就不在地上了）。
穿著的時候作息跟平常一樣，只是走路改成站起來搖搖擺擺地走、不會坐下（改成站著）。
至少穿 2 分鐘才會脫掉，脫下來的衣服留在原地，下一隻貓咪也可以穿。
畫法在 costume_sprite.py（圖在 costume_art.py）。
"""
from toy_render import TOYS, DRAW
from toy_styles import _style
import costume_sprite as CS

COSTUME_KIND = {"costume": "shark", "costume_frog": "frog", "costume_dino": "dino", "costume_bunny": "bunny"}
WEAR_MIN = 120.0                         # 穿上後至少穿 2 分鐘


def _draw(kind):
    def draw(p, st, t, layer="all"):
        if layer == "front" or st.get("worn"):
            return
        CS.paint_flat(p, kind, t)
    return draw


TOYS["costume"] = dict(tint=None, no_color=True, name="造型衣", emoji="🦈", w=CS.FLAT_W, h=CS.FLAT_H,
                       ground=CS.FLAT_G, style="鯊魚裝",
                       desc="攤在地上的造型衣：貓咪會鑽進去穿上，穿著的時候站起來搖搖擺擺地走、不坐下（改站著）；"
                            "至少穿 2 分鐘才脫，脫下來留在原地，別的貓咪也能穿。",
                       acts=["wear"], cap=1, weight=0.8)
DRAW["costume"] = _draw("shark")
_style("costume", "costume_frog", "青蛙裝", None, _draw("frog"), emoji="🐸")
_style("costume", "costume_dino", "恐龍裝", None, _draw("dino"), emoji="🦖")
_style("costume", "costume_bunny", "長耳兔裝", None, _draw("bunny"), emoji="🐰")
