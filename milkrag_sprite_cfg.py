"""
milkrag_sprite_cfg.py — 奶茶布偶貓用參考圖（milkrag_art.py、milkrag_art_front.py）畫：零件圖的座標設定
（照「新品種素材化 SOP」做的第四隻；組動作的程式都在 breed_sprite.py）
腳跟原本的布偶貓一樣：長腿（站、走、跑…時腳拉長 LEG_EXT）、腳的線另外用向量畫（粗細不變）。
"""
from PySide6.QtGui import QColor

import breed_sprite
import milkrag_art
import milkrag_art_front
import milkrag_art_sleep

breed_sprite.BREED_CONFIG["milkrag"] = dict(
    ART=milkrag_art, ART_FRONT=milkrag_art_front,
    S=0.165, AX=396.0, AY=516.0, CX=68.0, HIP_Y=430.0, HIP_FAR_Y=484.0,
    TAIL_PIVOT=(197.0, 352.0), NECK=(460.0, 340.0),
    EYES=((517.0, 273.0), (605.0, 273.0)), EYE_R=(22.0, 24.0), MOUTH=(560.0, 316.0),
    MASK=QColor("#c8ab94"), INK=QColor("#2a2622"), CREAM=QColor("#f8f0e5"), LINE_W=4.8,
    SIT_TILT=-30.0, SIT_PIVOT=(210.0, 512.0),
    LEG_FRONT_HIP_X=452.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=False, LEG_EXT=60.0, LEG_BACK_HIP_X=240.0,
    BFAR_HIP_X=300.0, SIT_FAR_DX=26.0,
    STRETCH_PIVOT=(490.0, 490.0), SLEEP_DROP=36.0,
    SIDE_HEAD_C=(560.0, 255.0), SIDE_HEAD_K=1.05,
    POSE_DX={"sit": 8.0, "groom": 8.0, "yawn": 8.0, "lick": 8.0, "sleep": -4.0},
    SF=0.28 / milkrag_art_front.UP,
    FRONT={"type": ("f_type", 1242.0, 1224.0)},
    BOX_RIM=(3795.0, 894.0), F_HEAD_C=(327.0, 543.0), F_HEAD_W=516.0,
    F_EYES=((225.0, 564.0), (420.0, 564.0)), F_EYE_R=(45.0, 48.0), F_MASK=QColor("#ceb49c"),
    # 換顏色：奶油色的底毛幾乎沒有彩度、奶茶色的花紋和尾巴彩度比較高（跟粉紅耳朵差不多）
    # → 毛用色相範圍找（fur_hue，不限彩度：fur_sat_min=0），粉紅、藍眼睛、白鬍鬚、黑線都不在範圍內；眼睛用位置找
    RECOLOR=dict(src_main="#f8f0e5", src_pat="#cdae94", default=("#f8f0e5", "#cdae94", "#7ccaee"),
                 fur_hue=(0.03, 0.15), fur_sat_min=0.0, sat_max=1.0, keep_light=None, eye_hue=(0.0, 0.0),
                 eyes={"head": [(517, 273, 17, 18), (605, 273, 17, 18)],
                       "f_head": [(225, 564, 36, 36), (420, 564, 36, 36)],
                       "f_type": [(1136, 591, 33, 33), (1338, 591, 33, 33)],
                       "f_box_cat": [(3753, 683, 30, 30), (3942, 693, 30, 30)]},
                 protect={"f_type": [(860, 1020, 1630, 1240)]}),
    OUTLINE_W=0.8,
    SIT_HEAD_PIV=(402.0, 278.0), SIT_TAIL_ANG=-62.0, SIT_DROP=0.0, SLEEP_HEAD=(-2.0, 8.0, 6.0), SLEEP_TAIL_ANG=-78.0,
    SLEEP_LOW_EXTRA=0.0, SLEEP_LOW=(9.0, 5.0), SLEEP_LOW_TAIL=None, SLEEP_RUMP=None, SIT_HIND_DX=100.0,
    SIT_GAP_FILL=None, SIT_HIND_UP=6.0, GROOM_SPLIT=0.5, GROOM_UPPER_ANG=35.0, GROOM_PAW=(14.0, 22.0),
    FFAR_FROM_FRONT=(40.0, 5.0), SIT_THIGH=None, BFAR_FROM_BACK=(45.0, 6.0), VEC_TAIL=None, FAR_EXT=0, SLEEP_IMG=dict(key="sleep_curl", foot=(323.0, 246.0), k=0.96, dx=0.0), ART_SLEEP=milkrag_art_sleep, BELLY_IMG=dict(key="belly_img", foot=(536.0, 197.0), k=0.666, dx=0.0), STANDUP_IMG=None,
)
