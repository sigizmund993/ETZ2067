#!/usr/bin/env python3
"""Комплект печати ETZ_Robot: разворачивает STL в положение печати и режет столы.

    python3 nabor.py stl          — print/detali/*.stl (уже лежат как надо, z = 0)
    python3 nabor.py rez [стол..] — G-code/3MF столов из STOLY в print/stoly/

Исходные STL (координаты модели) кладёт vygruzka_stl.py (FreeCADCmd) в .work/print/raw.
dn — какая сторона модели смотрит на стол. Оранжевые вставки (*_vstavka) —
в тех же координатах, что и их деталь: грузить вместе как части одного объекта
(двухцветная печать) или не печатать вовсе, останется рельеф 0.6 мм.
"""
import json, math, os, subprocess, sys, struct
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H))
RAW = R + "/.work/print/raw/"; DET = R + "/print/detali/"; OUT = R + "/print/stoly/"; TMP = R + "/.work/print/"
Zm, Zp = (0, 0, -1), (0, 0, 1)
# имя файла: (имя в модели, dn, вставка)
D = {
 "01_shkiv_plecha": ("Body003", Zm, None), "02_shkiv_predplechya": ("Body_Pulley2", Zp, "DK_Scale"),
 "03_homut_loktya_1": ("Body_Elbow", Zm, None), "04_homut_loktya_2": ("Body_Elbow2", Zp, None),
 "05_sharnir_tyagi": ("Body_RodJoint", Zm, None), "06_tyaga": ("Body_Rod", Zm, None),
 "07_stoyka_vala": ("FR_Column", Zm, None), "08_kronshteyn_Z": ("EF_Bracket", (1, 0, 0), None),
 "09_karetka_Z": ("CR_Carriage", Zm, "DK_CR_Carriage"), "10_golova_machty": ("CAM_Head", Zm, None),
 "11_stupitsa_konsoli": ("CAM_Hub", Zp, None), "12_kronshteyn_kamery": ("CAM_Bracket", (0.0868, -0.9962, 0), None),
 "13_kryshka_shkiva": ("Body_Cap", Zp, "DK_Cap"), "14_kryshka_loktya_1": ("Body_ElbowCap", Zp, "DK_ElbowCap"),
 "15_kryshka_loktya_2": ("Body_Elbow2Cap", Zp, "DK_Elbow2Cap"), "16_kryshka_sharnira": ("Body_RodJointCap", Zp, "DK_RodJointCap"),
 "17_kryshka_kronshteyna": ("EF_BracketCap", Zp, "DK_EF_BracketCap"), "18_kryshka_stupitsy": ("CAM_HubCap", Zp, "DK_CAM_HubCap"),
 "19_pult": ("FR_Pult", Zp, "DK_Pult"), "20_kozhuh_motora": ("DK_MotorCap", Zp, None),
 "21_homut_Holla_plecha": ("EL_HallBr1", Zp, None), "22_homut_Holla_predplechya": ("EL_HallBr2", Zp, None),
 "23_derzhatel_prisoski": ("CR_CupHolder", Zp, None),
 "24_shesternya_Z_z22": ("EF_GearZ", (0, -1, 0), None), "25_shesternya_shpindelya_z26": ("CR_GearSp", Zp, None),
 "26_shesternya_povorota_z13": ("CR_GearRt", Zm, None), "27_shesternya_kamery_z13": ("CAM_GearSv", Zm, None),
 "28_koltso_loktya": ("PW_SpOut", Zm, None), "29_prostavka_vala_20": ("Body_Prost", Zm, None),
 "30_prostavka_vala_12.5": ("PR_Up", Zm, None), "31_vtulka_vala_2.5": ("FR_ShaftBushLo", Zm, None),
 "32_vtulka_vala_4": ("FR_ShaftBushHi", Zm, None), "33_vtulka_loktya_5": ("PV_SpIn", Zm, None),
 "34_vtulka_shpindelya_10": ("CR_InnerSp", Zm, None), "35_udlinitel_shpindelya_6": ("CR_Ext", Zm, None),
 "36_vtulka_osi_kamery_8": ("CAM_SpIn", Zm, None), "37_shayba_osi_kamery_1": ("CAM_SpTop", Zm, None),
 "38_tsentrovka_machty_x2": ("CAM_CenLo", Zm, None), "39_vtulka_tyagi_x2": ("RD_VtulA", Zm, None),
}
# стол: (принтер, материал, процесс, [(номер, штук)])
STOLY = {
 "K1C_1_shkivy": ("K1C", "CF", "sila", [(1, 1), (2, 1), (6, 1)]),
 "K1C_2_ruka_osnovanie": ("K1C", "CF", "sila", [(3, 1), (4, 1), (5, 1), (7, 1), (9, 1), (12, 1)]),
 "K1C_3_Z_i_kamera": ("K1C", "CF", "sila", [(8, 1), (10, 1), (11, 1)]),
 "P1S_1_chernye": ("P1S", "PETG", "norma", [(13, 1), (14, 1), (15, 1), (16, 1), (17, 1), (18, 1), (19, 1), (20, 1), (21, 1), (22, 1)]),
 "P1S_2_oranzhevye": ("P1S", "PETG", "melkie", [(23, 1), (24, 1), (25, 1), (26, 1), (27, 1), (28, 1), (29, 1), (30, 1), (31, 1), (32, 1), (33, 1),
                                          (34, 1), (35, 1), (36, 1), (37, 1), (38, 2), (39, 2)]),
}


def load(p):
    d = open(p, "rb").read(); n = struct.unpack("<I", d[80:84])[0]
    return np.frombuffer(d[84:], dtype=[("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")], count=n)["v"].reshape(-1, 3, 3).astype(float)


def save(p, T):
    c = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n = c / np.maximum(np.linalg.norm(c, axis=1), 1e-12)[:, None]
    a = np.zeros(len(T), dtype=[("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]); a["n"] = n; a["v"] = T.reshape(-1, 9)
    open(p, "wb").write(b"ETZ".ljust(80) + struct.pack("<I", len(T)) + a.tobytes())


def rot(dn):
    a = np.array(dn, float); a /= np.linalg.norm(a); z = np.array([0, 0, -1.0])
    v = np.cross(a, z); c = a @ z
    if c < -0.9999: return np.diag([1.0, -1.0, -1.0])
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)


def stl():
    os.makedirs(DET, exist_ok=True)
    for f, (n, dn, ins) in D.items():
        T = load(RAW + n + ".stl") @ rot(dn).T; lo, hi = T.min((0, 1)), T.max((0, 1))
        o = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]); save(DET + f + ".stl", T - o)
        if ins: save(DET + f + "_vstavka.stl", load(RAW + ins + ".stl") @ rot(dn).T - o)
        print("%-30s %5.1f x %5.1f x %5.1f" % ((f,) + tuple(hi - lo)))


def profiles():
    P = {}
    j = lambda f: json.load(open(H + "/" + f, encoding="utf-8"))
    P["mK1C"], P["mP1S"] = "machine_K1C.json", "machine_P1S.json"
    for pr, base in (("K1C", "process_derzhatel_K1C.json"), ("P1S", "process_karetka_P1S.json")):
        for k, o in (("sila", dict(wall_loops="5", sparse_infill_density="40%", layer_height="0.2")),
                     ("norma", dict(wall_loops="4", sparse_infill_density="25%", layer_height="0.2")),
                     ("melkie", dict(wall_loops="4", sparse_infill_density="100%", layer_height="0.16"))):
            p = j(base); p.update(o, sparse_infill_pattern="gyroid", enable_support="1", support_type="tree(auto)",
                                  support_on_build_plate_only="1", support_threshold_angle="35", brim_type="auto_brim", elefant_foot_compensation="0.15",
                                  top_shell_layers="5", bottom_shell_layers="5")
            p["name"] = "ETZ %s %s" % (k, pr); P["p%s%s" % (pr, k)] = TMP + "p_%s_%s.json" % (pr, k); json.dump(p, open(P["p%s%s" % (pr, k)], "w"), ensure_ascii=False)
    f = j("filament_PETG_K1.json"); f.update(filament_type=["PETG-CF"], filament_max_volumetric_speed=["8"], nozzle_temperature=["255"], nozzle_temperature_initial_layer=["255"], filament_density=["1.29"])
    P["fK1CCF"] = TMP + "f_CF.json"; json.dump(f, open(P["fK1CCF"], "w"), ensure_ascii=False)
    P["fP1SPETG"] = "filament_PETG_P1S.json"
    return {k: (v if v.startswith("/") else H + "/" + v) for k, v in P.items()}


def rez(names):
    os.makedirs(OUT, exist_ok=True); P = profiles(); N = {int(f[:2]): f for f in D}
    def one(s):
        pr, mt, ps, what = STOLY[s]; files = [DET + N[i] + ".stl" for i, q in what for _ in range(q)]
        out = TMP + s; os.makedirs(out, exist_ok=True)
        return subprocess.Popen(["flatpak", "run", "com.orcaslicer.OrcaSlicer", "--load-settings", P["m" + pr] + ";" + P["p" + pr + ps], "--load-filaments", P["f" + pr + mt],
             "--allow-newer-file", "--orient", "0", "--arrange", "1", "--ensure-on-bed", "--curr-bed-type", "Textured PEI Plate", "--slice", "0", "--outputdir", out, "--export-3mf", s + ".3mf"] + files,
             stdout=open(out + "/log.txt", "w"), stderr=subprocess.STDOUT)
    for i in range(0, len(names), 2):
        w = [(s, one(s)) for s in names[i:i + 2]]
        for s, p in w: print(s, "код", p.wait(), sorted(os.listdir(TMP + s)))


if __name__ == "__main__":
    if sys.argv[1] == "stl": stl()
    else: rez(sys.argv[2:] or list(STOLY))
