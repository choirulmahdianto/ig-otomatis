"""Membuat gambar unggahan Instagram (JPEG 1080x1350, rasio 4:5) dari satu postingan blog.
Masukan: JSON {judul, label, pembuka, isi:[...], ringkasan:[...], url}
Keluaran: slide-1.jpg (sampul), slide-2.jpg (isi tulisan), slide-3.jpg (ringkasan/ajakan)."""
import json, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350
TEAL, TEAL_D, TEAL_L, INK, MUTED = (23,128,143), (12,78,88), (230,243,245), (34,40,44), (90,100,105)
import os
_FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts")
F_B = os.path.join(_FD, "Inter-Bold.otf")
F_S = os.path.join(_FD, "Inter-SemiBold.otf")
F_R = os.path.join(_FD, "Inter-Regular.otf")
def f(p, s): return ImageFont.truetype(p, s)

def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def kerangka(no, total):
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 14], fill=TEAL)
    d.rectangle([0, H-110, W, H], fill=TEAL_D)
    d.text((70, H-55), "informasiserangga.com", font=f(F_S, 34), fill="white", anchor="lm")
    d.text((W-70, H-55), f"{no}/{total}", font=f(F_R, 30), fill=(190,225,230), anchor="rm")
    return im, d

def kumbang(d, cx, cy, s, warna):
    # ikon kumbang sederhana (garis), bukan gambar jenis tertentu
    d.ellipse([cx-s*.55, cy-s*.45, cx+s*.55, cy+s*.95], outline=warna, width=int(s*.09))
    d.ellipse([cx-s*.3, cy-s*.85, cx+s*.3, cy-s*.35], outline=warna, width=int(s*.09))
    d.line([cx, cy-s*.42, cx, cy+s*.95], fill=warna, width=int(s*.07))
    for k in (-1, 1):
        for dy in (0, .35, .7):
            d.line([cx+k*s*.55, cy+s*dy, cx+k*s*.95, cy+s*(dy-.15)], fill=warna, width=int(s*.07))
        d.line([cx+k*s*.15, cy-s*.85, cx+k*s*.4, cy-s*1.15], fill=warna, width=int(s*.06))

def sampul(p, total):
    im, d = kerangka(1, total)
    d.rectangle([0, 14, W, 420], fill=TEAL_L)
    kumbang(d, W-180, 220, 105, TEAL)
    lab = f(F_S, 32); tw = d.textlength(p["label"].upper(), font=lab)
    d.rounded_rectangle([70, 90, 70+tw+48, 150], radius=30, fill=TEAL)
    d.text((94, 120), p["label"].upper(), font=lab, fill="white", anchor="lm")
    d.text((70, 250), p.get("kepala", "Artikel baru"), font=f(F_B, 56), fill=TEAL_D)
    d.text((70, 322), p.get("subkepala", "di situs Informasi Serangga"), font=f(F_R, 36), fill=TEAL_D)
    y = 490; ft = f(F_B, 68)
    for ln in wrap(d, p["judul"], ft, W-140)[:5]:
        d.text((70, y), ln, font=ft, fill=INK); y += 84
    y += 30; fr = f(F_R, 36)
    teks = p["pembuka"]
    while len(wrap(d, teks, fr, W-140)) > 4 and ". " in teks.rstrip(". "):
        teks = teks.rstrip(". ").rsplit(". ", 1)[0] + "."   # buang kalimat terakhir, jangan potong di tengah
    for ln in wrap(d, teks, fr, W-140)[:4]:
        d.text((70, y), ln, font=fr, fill=MUTED); y += 50
    if total > 1:
        d.text((70, H-170), p.get("geser", "Geser untuk ringkasannya") + "  →", font=f(F_S, 34), fill=TEAL)
    else:
        d.rounded_rectangle([70, H-290, W-70, H-150], radius=24, fill=TEAL_L)
        d.text((100, H-220), "Baca selengkapnya: tautan di bio", font=f(F_S, 38), fill=TEAL_D, anchor="lm")
    return im

def daftar(no, total, judul, butir, catatan):
    im, d = kerangka(no, total)
    d.text((70, 110), judul, font=f(F_B, 60), fill=TEAL_D)
    y = 230; fb = f(F_R, 40); fn = f(F_B, 40)
    batas = H - 360 if catatan else H - 150
    for i, b in enumerate(butir[:6], 1):
        lines = wrap(d, b, fb, W-230)
        if len(lines) > 3:
            lines = lines[:3]; lines[-1] = lines[-1].rstrip(".,;:") + "…"
        if y + 54 * len(lines) > batas:
            break
        d.ellipse([70, y-2, 124, y+52], fill=TEAL)
        d.text((97, y+25), str(i), font=fn, fill="white", anchor="mm")
        for ln in lines:
            d.text((150, y), ln, font=fb, fill=INK); y += 54
        y += 34
    if catatan:
        d.rounded_rectangle([70, H-330, W-70, H-150], radius=24, fill=TEAL_L)
        yy = H-300
        for ln in wrap(d, catatan, f(F_S, 36), W-200):
            d.text((100, yy), ln, font=f(F_S, 36), fill=TEAL_D); yy += 50
    return im

AJAKAN = "Tulisan lengkap dan daftar pustaka: tautan di bio @informasiserangga"

def buat_slide(p):
    """p: dict judul, label, pembuka, isi (list), ringkasan (list). Hasil: list Image."""
    if p.get("slide_isi"):  # konten khusus (fitur situs, istilah): slide ditulis tangan
        rencana = [(s["judul"], s["butir"], s.get("catatan")) for s in p["slide_isi"]]
        total = 1 + len(rencana)
        return [sampul(p, total)] + [daftar(n, total, *r) for n, r in enumerate(rencana, 2)]
    isi = p.get("isi") or []
    ketiga = None
    if p.get("ringkasan"): ketiga = ("Ringkasan", p["ringkasan"])
    elif p.get("gejala"): ketiga = ("Kenali dari gejalanya", p["gejala"])
    elif p.get("istilah"): ketiga = ("Istilah penting", p["istilah"])
    rencana = []
    if len(isi) >= 2: rencana.append(("Isi tulisan", isi, None if ketiga else AJAKAN))
    if ketiga: rencana.append((ketiga[0], ketiga[1], AJAKAN))
    total = 1 + len(rencana)
    out = [sampul(p, total)]
    for n, (jd, butir, cat) in enumerate(rencana, 2):
        out.append(daftar(n, total, jd, butir, cat))
    return out

if __name__ == "__main__":
    p = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]
    for i, im in enumerate(buat_slide(p), 1):
        im.save(f"{out}/slide-{i}.jpg", "JPEG", quality=90)
