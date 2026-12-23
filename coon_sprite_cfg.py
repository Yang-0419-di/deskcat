"""
coon_sprite_cfg.py — 緬因貓用參考圖（coon_art.py、coon_art_front.py）畫：零件圖的座標設定
（照「新品種素材化 SOP」做的第二隻；組動作的程式都在 breed_sprite.py）
"""
from PySide6.QtGui import QColor

import breed_sprite
import coon_art
import coon_art_front

breed_sprite.BREED_CONFIG["mainecoon"] = dict(
    ART=coon_art, ART_FRONT=coon_art_front,
    S=0.215, AX=300.0, AY=388.0, CX=68.0, HIP_Y=312.0, HIP_FAR_Y=350.0,
    TAIL_PIVOT=(150.0, 250.0), NECK=(410.0, 268.0),
    EYES=((373.0, 198.0), (439.0, 198.0)), EYE_R=(22.0, 23.0), MOUTH=(410.0, 236.0),
    MASK=QColor("#b3ada6"), INK=QColor("#2a2826"), CREAM=QColor("#fbf9ef"), LINE_W=4.6,
    SIT_TILT=-30.0, SIT_PIVOT=(170.0, 386.0),
    LEG_FRONT_HIP_X=325.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=True, LEG_BACK_HIP_X=150.0, BFAR_HIP_X=225.0, SIT_FAR_DX=28.0,
    STRETCH_PIVOT=(330.0, 360.0), SLEEP_DROP=62.0,
    SIDE_HEAD_C=(406.0, 205.0), SIDE_HEAD_K=1.1,
    POSE_DX={"sit": 16.0, "groom": 16.0, "yawn": 16.0, "lick": 16.0, "sleep": 4.0},
    SF=0.36 / coon_art_front.UP,
    FRONT={"type": ("f_type", 939.0, 1002.0)},
    BOX_RIM=(2850.0, 735.0), F_HEAD_C=(264.0, 546.0), F_HEAD_W=345.0,
    F_EYES=((195.0, 516.0), (330.0, 516.0)), F_EYE_R=(40.0, 42.0), F_MASK=QColor("#b3ada6"),
)
