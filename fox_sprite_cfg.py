"""
fox_sprite_cfg.py — 狐狸用參考圖（fox_art.py、fox_art_front.py）畫：零件圖的座標設定
（照「新品種素材化 SOP」做的第五隻；組動作的程式都在 breed_sprite.py）
狐狸的小腿是深咖啡色的「襪子」，腳的線留在圖上（不用向量線、不拉長：狐狸的腳本來就長）。
遠側的前腳、後腳都用近側的腳暗一點（參考圖的遠側前腳是抬起來的）。
第二版參考圖（大頭、正面臉）：原圖面向左，拆零件前先左右翻成面向右。
"""
from PySide6.QtGui import QColor

import breed_sprite
import fox_art
import fox_art_front
import fox_art_sleep

breed_sprite.BREED_CONFIG["fox"] = dict(
    ART=fox_art, ART_FRONT=fox_art_front,
    S=0.185, AX=245.0, AY=450.0, CX=68.0, HIP_Y=358.0, HIP_FAR_Y=360.0,
    TAIL_PIVOT=(142.0, 250.0), NECK=(325.0, 248.0),
    EYES=((355.0, 184.0), (446.0, 182.0)), EYE_R=(26.0, 24.0), MOUTH=(410.0, 232.0),
    MASK=QColor("#f2974d"), INK=QColor("#442215"), CREAM=QColor("#f2974d"), LINE_W=3.8,
    SIT_TILT=-18.0, SIT_PIVOT=(118.0, 447.0),
    LEG_FRONT_HIP_X=320.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=True, LEG_EXT=0.0, LEG_BACK_HIP_X=125.0,
    BFAR_HIP_X=230.0, SIT_FAR_DX=8.0,
    STRETCH_PIVOT=(340.0, 445.0), SLEEP_DROP=95.0,
    SIDE_HEAD_C=(390.0, 178.0), SIDE_HEAD_K=1.0,
    POSE_DX={"sit": 8.0, "groom": 8.0, "yawn": 8.0, "lick": 8.0, "sleep": -4.0},
    SF=0.36 / fox_art_front.UP,
    FRONT={"type": ("f_type", 936.0, 950.0)},
    BOX_RIM=(2865.0, 738.0), F_HEAD_C=(255.0, 450.0), F_HEAD_W=440.0,
    F_EYES=((180.0, 486.0), (318.0, 486.0)), F_EYE_R=(36.0, 38.0), F_MASK=QColor("#f2964a"),
    # 換顏色：橘毛很鮮豔 → 毛用色相範圍找（白色的胸口、尾巴尖彩度低，不會被換掉；深咖啡色的襪子跟著變深一點），眼睛用位置找
    RECOLOR=dict(src_main="#f2974d", src_pat="#d27a3c", default=("#f2974d", "#d27a3c", "#b5782e"),
                 fur_hue=(0.02, 0.13), sat_max=1.0, keep_light=None, eye_hue=(0.0, 0.0),
                 eyes={"head": [(355, 184, 18, 16), (446, 182, 15, 15)],
                       "f_head": [(180, 486, 28, 28), (318, 486, 28, 28)],
                       "f_type": [(846, 492, 27, 27), (1002, 492, 27, 27)],
                       "f_box_cat": [(2805, 564, 26, 26), (2946, 576, 26, 26)],
                       "f_standup": [(1527, 324, 27, 27), (1668, 324, 27, 27)]},
                 protect={"f_type": [(640, 810, 1225, 965)]}),
    OUTLINE_W=0.8,
    SIT_HEAD_PIV=(262.0, 228.0), SIT_TAIL_ANG=-8.0, SIT_DROP=55.0, SLEEP_HEAD=(-2.0, 8.0, 6.0), SLEEP_TAIL_ANG=6.0,
    SLEEP_LOW_EXTRA=0.0, SLEEP_LOW=(9.0, 6.0), SLEEP_LOW_TAIL=None, SLEEP_RUMP=None, SIT_HIND_DX=None,
    SIT_GAP_FILL=None, SIT_HIND_UP=6.0, GROOM_SPLIT=0.5, GROOM_UPPER_ANG=35.0, GROOM_PAW=(14.0, 22.0),
    FFAR_FROM_FRONT=(40.0, 5.0), SIT_THIGH=None, BFAR_FROM_BACK=(55.0, 6.0), VEC_TAIL=(55.0, 98.0), FAR_EXT=30, SLEEP_IMG=dict(key="sleep_curl", foot=(305.0, 262.0), k=0.8, dx=0.0), ART_SLEEP=fox_art_sleep, BELLY_IMG=dict(key="belly_img", foot=(614.0, 293.0), k=0.5, dx=0.0), STANDUP_IMG=dict(key="f_standup", foot=(1590.0, 990.0), k=0.86),
)
