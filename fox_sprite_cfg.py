"""
fox_sprite_cfg.py — 狐狸用參考圖（fox_art.py、fox_art_front.py）畫：零件圖的座標設定
（照「新品種素材化 SOP」做的第五隻；組動作的程式都在 breed_sprite.py）
狐狸的小腿是深咖啡色的「襪子」，腳的線留在圖上（不用向量線、不拉長：狐狸的腳本來就長）。
遠側的前腳、後腳都用近側的腳暗一點（參考圖的遠側前腳是抬起來的）。
"""
from PySide6.QtGui import QColor

import breed_sprite
import fox_art
import fox_art_front
import fox_art_sleep

breed_sprite.BREED_CONFIG["fox"] = dict(
    ART=fox_art, ART_FRONT=fox_art_front,
    S=0.2, AX=346.0, AY=440.0, CX=68.0, HIP_Y=338.0, HIP_FAR_Y=320.0,
    TAIL_PIVOT=(210.0, 290.0), NECK=(440.0, 235.0),
    EYES=((495.0, 170.0), (545.0, 163.0)), EYE_R=(12.0, 10.0), MOUTH=(530.0, 220.0),
    MASK=QColor("#e0934c"), INK=QColor("#42291c"), CREAM=QColor("#e8974e"), LINE_W=4.0,
    SIT_TILT=-28.0, SIT_PIVOT=(200.0, 436.0),
    LEG_FRONT_HIP_X=396.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=True, LEG_EXT=0.0, LEG_BACK_HIP_X=200.0,
    BFAR_HIP_X=295.0, SIT_FAR_DX=8.0,
    STRETCH_PIVOT=(430.0, 432.0), SLEEP_DROP=110.0,
    SIDE_HEAD_C=(495.0, 165.0), SIDE_HEAD_K=1.0,
    POSE_DX={"sit": 8.0, "groom": 8.0, "yawn": 8.0, "lick": 8.0, "sleep": -4.0},
    SF=0.36 / fox_art_front.UP,
    FRONT={"type": ("f_type", 952.0, 1008.0)},
    BOX_RIM=(2880.0, 774.0), F_HEAD_C=(274.0, 487.0), F_HEAD_W=381.0,
    F_EYES=((200.0, 530.0), (345.0, 530.0)), F_EYE_R=(25.0, 27.0), F_MASK=QColor("#ef893e"),
    # 換顏色：橘毛很鮮豔 → 毛用色相範圍找（白色的胸口、尾巴尖彩度低，不會被換掉；深咖啡色的襪子跟著變深一點），眼睛用位置找
    RECOLOR=dict(src_main="#e8984d", src_pat="#c8723f", default=("#e8984d", "#c8723f", "#b5782e"),
                 fur_hue=(0.02, 0.13), sat_max=1.0, keep_light=None, eye_hue=(0.0, 0.0),
                 eyes={"head": [(495, 170, 9, 9), (545, 163, 6, 7)],
                       "f_head": [(200, 530, 25, 26), (345, 530, 25, 26)],
                       "f_type": [(881, 543, 22, 22), (1020, 543, 22, 22)],
                       "f_box_cat": [(2835, 615, 21, 21), (2955, 615, 21, 21)]},
                 protect={"f_type": [(670, 870, 1240, 1020)]}),
    OUTLINE_W=0.8,
    SIT_HEAD_PIV=(408.0, 196.0), SIT_TAIL_ANG=-8.0, SIT_DROP=0.0, SLEEP_HEAD=(-2.0, 8.0, 6.0), SLEEP_TAIL_ANG=6.0,
    SLEEP_LOW_EXTRA=0.0, SLEEP_LOW=(9.0, 6.0), SLEEP_LOW_TAIL=None, SLEEP_RUMP=None, SIT_HIND_DX=None,
    SIT_GAP_FILL=None, SIT_HIND_UP=6.0, GROOM_SPLIT=0.5, GROOM_UPPER_ANG=35.0, GROOM_PAW=(14.0, 22.0),
    FFAR_FROM_FRONT=(40.0, 5.0), SIT_THIGH=None, BFAR_FROM_BACK=(45.0, 6.0), VEC_TAIL=(48.0, 282.0), FAR_EXT=30, SLEEP_IMG=dict(key="sleep_curl", foot=(305.0, 262.0), k=0.8, dx=0.0), ART_SLEEP=fox_art_sleep, BELLY_IMG=dict(key="belly_img", foot=(524.0, 175.0), k=0.548, dx=0.0),
)
