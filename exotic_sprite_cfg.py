"""
exotic_sprite_cfg.py — 加菲貓（異國短毛貓）用參考圖（exotic_art.py、exotic_art_front.py）畫：零件圖的座標設定
（照「新品種素材化 SOP」做的第三隻；組動作的程式都在 breed_sprite.py）
"""
from PySide6.QtGui import QColor

import breed_sprite
import exotic_art
import exotic_art_front
import exotic_art_sleep

breed_sprite.BREED_CONFIG["exotic"] = dict(
    ART=exotic_art, ART_FRONT=exotic_art_front,
    S=0.155, AX=425.0, AY=476.0, CX=68.0, HIP_Y=360.0, HIP_FAR_Y=400.0,
    TAIL_PIVOT=(210.0, 282.0), NECK=(560.0, 265.0),
    EYES=((580.0, 188.0), (674.0, 188.0)), EYE_R=(25.0, 27.0), MOUTH=(633.0, 236.0),
    MASK=QColor("#eab36f"), INK=QColor("#38251c"), CREAM=QColor("#f8d9a6"), LINE_W=5.0,
    SIT_TILT=-14.0, SIT_PIVOT=(215.0, 474.0),
    LEG_FRONT_HIP_X=495.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=True, LEG_EXT=0.0, LEG_BACK_HIP_X=225.0, BFAR_HIP_X=350.0,
    SIT_FAR_DX=34.0,
    STRETCH_PIVOT=(520.0, 470.0), SLEEP_DROP=88.0,
    SIDE_HEAD_C=(612.0, 195.0), SIDE_HEAD_K=1.25,
    POSE_DX={"sit": 16.0, "groom": 16.0, "yawn": 16.0, "lick": 16.0, "sleep": 4.0},
    SF=0.28 / exotic_art_front.UP,
    FRONT={"type": ("f_type", 1296.0, 1191.0)},
    BOX_RIM=(3870.0, 855.0), F_HEAD_C=(396.0, 555.0), F_HEAD_W=560.0,
    F_EYES=((297.0, 543.0), (498.0, 543.0)), F_EYE_R=(56.0, 60.0), F_MASK=QColor("#eeb877"),
    # 換顏色：橘色的毛很鮮豔、眼睛也是橘色系 → 毛用色相範圍找（fur_hue），眼睛用位置找（eyes：每塊零件上虹膜的橢圓）
    RECOLOR=dict(src_main="#e9a962", src_pat="#cc7c3e", default=("#e9a962", "#cc7c3e", "#b9802f"),
                 fur_hue=(0.03, 0.16), sat_max=1.0, keep_light=None, eye_hue=(0.0, 0.0),
                 eyes={"head": [(580, 188, 17, 16), (674, 188, 15, 15)],
                       "f_head": [(297, 543, 38, 36), (498, 543, 38, 36)],
                       "f_type": [(1191, 562, 36, 36), (1398, 562, 36, 36)],
                       "f_box_cat": [(3762, 660, 33, 33), (3954, 663, 33, 33)]},
                 protect={"f_type": [(885, 1000, 1710, 1200)]}),
    OUTLINE_W=0.8,
    SIT_HEAD_PIV=(495.0, 178.0), SIT_TAIL_ANG=4.0, SIT_DROP=58.0, SLEEP_HEAD=(-1.0, 2.0, 2.0), SLEEP_TAIL_ANG=-6.0, SLEEP_LOW_EXTRA=0.0, SLEEP_LOW=(12.0, 6.0), SLEEP_LOW_TAIL=(-42.0, 205.0, 238.0), SLEEP_RUMP=(240.0, 209.0, 168.0, 264.0, 192.0, 214.0), SIT_HIND_DX=120.0, SIT_THIGH=None, BFAR_FROM_BACK=None, VEC_TAIL=None, FAR_EXT=0, SLEEP_IMG=dict(key="sleep_curl", foot=(318.0, 250.0), k=0.97, dx=0.0), ART_SLEEP=exotic_art_sleep, BELLY_IMG=dict(key="belly_img", foot=(522.0, 197.0), k=0.707, dx=0.0), STANDUP_IMG=None, SIT_HIND_UP=10.0, GROOM_SPLIT=0.5, GROOM_UPPER_ANG=35.0, GROOM_PAW=(14.0, 22.0), FFAR_FROM_FRONT=(45.0, 8.0), SIT_GAP_FILL=(250.0, 335.0, 380.0, 425.0, 400.0, 290.0),
)
