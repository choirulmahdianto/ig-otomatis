"""Bot informasiserangga.com -> Instagram.

Perintah:
  cek                 baca feed Blogger, siapkan slide + caption untuk postingan baru (antrean/<id>/)
  terbitkan <id>      unggah antrean/<id>/ ke Instagram sebagai carousel (atau foto tunggal)
  segarkan-token      minta token Instagram baru (ditulis ke berkas yang diberikan IG_TOKEN_OUT)
  periksa             cek token tanpa memposting: nama akun, jenis akun, sisa kuota unggah

Lingkungan:
  FEED_URL            default feed JSON Blogger informasiserangga.com
  IG_TOKEN            token Instagram (rahasia repo)
  IG_USER_ID          id akun Instagram (rahasia repo, boleh kosong: diambil dari token)
  IG_API_VERSION      default v22.0
  GITHUB_REPOSITORY   diisi otomatis oleh GitHub Actions (untuk alamat gambar publik)
  CABANG              cabang tempat gambar disimpan, default main
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser

AKAR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(AKAR, "skrip"))
import kartu  # noqa: E402

FEED = os.environ.get("FEED_URL", "https://www.informasiserangga.com/feeds/posts/default?alt=json&orderby=published&max-results=15")
STATUS = os.path.join(AKAR, "data", "status.json")
ANTREAN = os.path.join(AKAR, "antrean")
VERSI = os.environ.get("IG_API_VERSION", "v22.0")
TAGAR_TETAP = ["#informasiserangga", "#serangga", "#entomologi"]
LEWATI_H2 = ("daftar pustaka", "referensi", "rujukan", "sumber")


# ---------- membaca isi postingan ----------
class Pengurai(HTMLParser):
    """Ambil paragraf pertama, subjudul h2, daftar di bawah h2 'Ringkasan' dan 'Istilah',
    serta baris tabel di bawah h2 'Cocokkan gejala' (kolom 1 gejala, kolom 2 dugaan hama)."""
    def __init__(self):
        super().__init__()
        self.paragraf, self.h2, self.ringkasan, self.istilah, self.gejala = [], [], [], [], []
        self._tag, self._buf, self._h2_kini = None, [], ""
        self._sel, self._baris, self._dalam_sel = [], None, False

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "h2", "li"):
            self._tag, self._buf = tag, []
        elif tag == "tr":
            self._baris, self._kepala = [], False
        elif tag in ("td", "th") and self._baris is not None:
            self._dalam_sel, self._sel = True, []
            if tag == "th": self._kepala = True

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._dalam_sel:
            self._baris.append(re.sub(r"\s+", " ", "".join(self._sel)).strip()); self._dalam_sel = False
            return
        if tag == "tr" and self._baris is not None:
            b, self._baris = self._baris, None
            if (self._h2_kini.startswith("cocokkan gejala") and len(b) >= 2 and b[0] and b[1]
                    and not self._kepala and not b[1].lower().startswith("dugaan")):
                gejala = re.split(r"(?<=[.!?])\s+", b[0])[0].rstrip(".")
                self.gejala.append(f"{b[1]}: {gejala[0].lower() + gejala[1:]}")
            return
        if tag != self._tag:
            return
        teks = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        if tag == "p" and teks and not self.h2:
            self.paragraf.append(teks)
        elif tag == "h2" and teks:
            self.h2.append(teks); self._h2_kini = bersih_h2(teks).lower()
        elif tag == "li" and teks and self._h2_kini.startswith("ringkasan"):
            self.ringkasan.append(teks)
        elif tag == "li" and teks and self._h2_kini.startswith("istilah"):
            self.istilah.append(teks)
        self._tag = None

    def handle_data(self, data):
        if self._dalam_sel:
            self._sel.append(data)
        if self._tag:
            self._buf.append(data)


def kalimat_awal(teks, n=2, maks=230):
    bagian = re.split(r"(?<=[.!?])\s+", teks)
    out = ""
    for k in bagian[:n]:
        if len(out) + len(k) > maks and out:
            break
        out = (out + " " + k).strip()
    return out[:maks]


def bersih_h2(t):
    return re.sub(r"^\d+[.)]\s*", "", t).strip()


def dari_entri(e):
    pid = e["id"]["$t"].split("post-")[-1]
    judul = html.unescape(e["title"]["$t"]).strip()
    url = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
    label = [c["term"] for c in e.get("category", [])]
    isi_html = e.get("content", e.get("summary", {})).get("$t", "")
    p = Pengurai(); p.feed(isi_html)
    h2 = [bersih_h2(h) for h in p.h2
          if not h.lower().startswith(LEWATI_H2) and not h.lower().startswith("ringkasan")]
    if p.paragraf:
        pembuka = kalimat_awal(p.paragraf[0])
    else:
        polos = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", isi_html))).strip()
        pembuka = kalimat_awal(polos)
    return {"id": pid, "judul": judul, "url": url, "label_semua": label,
            "label": label[0] if label else "Artikel",
            "terbit": e["published"]["$t"], "pembuka": pembuka,
            "isi": h2[:6], "ringkasan": p.ringkasan[:6],
            "gejala": p.gejala[:6], "istilah": p.istilah[:6]}


def tagar(labels, maks=5):
    """Paling banyak 5 tagar: 3 dari label postingan, lalu #informasiserangga dan #serangga."""
    dari_label = []
    for l in labels:
        t = "#" + re.sub(r"[^0-9a-z]", "", l.lower())
        if len(t) > 2 and t not in dari_label and t not in TAGAR_TETAP:
            dari_label.append(t)
    out = dari_label[:maks - 2] + ["#informasiserangga", "#serangga"]
    for t in TAGAR_TETAP + dari_label[maks - 2:]:
        if len(out) >= maks:
            break
        if t not in out:
            out.append(t)
    return out[:maks]


def caption(p):
    baris = [f"Artikel baru: {p['judul']}", ""]
    if p["pembuka"]:
        baris += [p["pembuka"], ""]
    if len(p["isi"]) >= 2:
        baris.append("Yang dibahas:")
        baris += [f"{i}. {h}" for i, h in enumerate(p["isi"], 1)]
        baris.append("")
    baris += ["Tulisan lengkapnya ada di informasiserangga.com (tautan di bio).", "",
              " ".join(tagar(p["label_semua"]))]
    return "\n".join(baris)[:2150]


# ---------- status ----------
def muat_status():
    if os.path.exists(STATUS):
        return json.load(open(STATUS, encoding="utf-8"))
    return None


def simpan_status(s):
    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    json.dump(s, open(STATUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def ambil_json(url, data=None, metode=None):
    req = urllib.request.Request(url, data=data, method=metode,
                                 headers={"User-Agent": "informasiserangga-ig-bot"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as err:
        raise SystemExit(f"HTTP {err.code} dari {url.split('?')[0]}: {err.read().decode()[:500]}")


def tulis_keluaran(nama, nilai):
    f = os.environ.get("GITHUB_OUTPUT")
    if f:
        with open(f, "a") as h:
            h.write(f"{nama}={nilai}\n")
    print(f"{nama}={nilai}")


def siapkan(p):
    folder = os.path.join(ANTREAN, p["id"]); os.makedirs(folder, exist_ok=True)
    slides = kartu.buat_slide(p)
    for i, im in enumerate(slides, 1):
        im.save(os.path.join(folder, f"slide-{i}.jpg"), "JPEG", quality=90)
    open(os.path.join(folder, "caption.txt"), "w", encoding="utf-8").write(caption(p))
    p["jumlah_slide"] = len(slides)
    json.dump(p, open(os.path.join(folder, "data.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


def cmd_cek():
    feed = ambil_json(FEED)
    entri = [dari_entri(e) for e in feed["feed"].get("entry", [])]
    s = muat_status()
    if s is None:
        # Jalan pertama: catat semua postingan lama supaya tidak ikut diunggah.
        s = {"dilihat": {p["id"]: "lama" for p in entri}, "terbit": {}}
        simpan_status(s)
        print(f"Jalan pertama: {len(entri)} postingan lama dicatat, tidak ada yang diunggah.")
        tulis_keluaran("baru", "")
        return
    baru = [p for p in sorted(entri, key=lambda x: x["terbit"]) if p["id"] not in s["dilihat"]]
    for p in baru:
        siapkan(p)
        s["dilihat"][p["id"]] = "antre"
        print(f"Disiapkan: {p['id']} {p['judul']}")
    simpan_status(s)
    tulis_keluaran("baru", " ".join(p["id"] for p in baru))


def cmd_siapkan(pid):
    """Siapkan satu postingan tertentu (mis. untuk uji), walau sudah tercatat lama."""
    feed = ambil_json(FEED)
    for e in feed["feed"].get("entry", []):
        p = dari_entri(e)
        if p["id"] == pid:
            siapkan(p)
            s = muat_status() or {"dilihat": {}, "terbit": {}}
            s["dilihat"][pid] = "antre"; simpan_status(s)
            print(f"Disiapkan: {pid} {p['judul']}")
            return
    raise SystemExit(f"Postingan {pid} tidak ada di {FEED.split('?')[0]} (15 terbaru).")


# ---------- Instagram ----------
def token():
    return os.environ["IG_TOKEN"].strip()


def token_facebook():
    """Token dari login Facebook/pengguna sistem (EAA...) dipakai di graph.facebook.com;
    token Instagram Login (IG...) dipakai di graph.instagram.com."""
    return token().startswith("EAA")


def basis():
    host = "graph.facebook.com" if token_facebook() else "graph.instagram.com"
    return f"https://{host}/{VERSI}"


def api(jalur, **param):
    param["access_token"] = token()
    return ambil_json(f"{basis()}/{jalur}", data=urllib.parse.urlencode(param).encode(), metode="POST")


def api_get(jalur, **param):
    param["access_token"] = token()
    return ambil_json(f"{basis()}/{jalur}?" + urllib.parse.urlencode(param))


def id_pengguna():
    uid = os.environ.get("IG_USER_ID", "").strip()
    if uid:
        return uid
    if token_facebook():
        raise SystemExit("Token Facebook (EAA...) perlu IG_USER_ID (variabel atau rahasia repo).")
    return str(api_get("me", fields="user_id,username")["user_id"])


def cmd_periksa():
    if token_facebook():
        uid = id_pengguna()
        akun = api_get(uid, fields="username,name")
        print(f"Token (jenis Facebook) bisa membaca akun Instagram @{akun.get('username')}.")
    else:
        me = api_get("me", fields="user_id,username,account_type")
        print(f"Token (jenis Instagram) berlaku untuk @{me.get('username')} (jenis akun: {me.get('account_type', '?')}).")
        uid = os.environ.get("IG_USER_ID", "").strip() or str(me["user_id"])
    try:
        kuota = api_get(f"{uid}/content_publishing_limit", fields="quota_usage,config")
        print(f"Kuota unggah 24 jam: {json.dumps(kuota.get('data', kuota))}")
    except SystemExit as err:
        print(f"Kuota unggah tidak terbaca: {err}")


def tunggu_siap(cid, batas=30):
    for _ in range(batas):
        st = api_get(cid, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Wadah {cid} gagal: {st}")
        time.sleep(5)
    raise SystemExit(f"Wadah {cid} belum siap setelah {batas * 5} detik")


def cmd_terbitkan(pid):
    s = muat_status()
    if s and pid in s.get("terbit", {}):
        print(f"{pid} sudah terbit: {s['terbit'][pid].get('permalink')}. Tidak diunggah lagi.")
        return
    folder = os.path.join(ANTREAN, pid)
    data = json.load(open(os.path.join(folder, "data.json"), encoding="utf-8"))
    cap = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read()
    repo, cabang = os.environ["GITHUB_REPOSITORY"], os.environ.get("CABANG", "main")
    alamat = [f"https://raw.githubusercontent.com/{repo}/{cabang}/antrean/{pid}/slide-{i}.jpg"
              for i in range(1, data["jumlah_slide"] + 1)]
    uid = id_pengguna()
    if len(alamat) == 1:
        cid = api(f"{uid}/media", image_url=alamat[0], caption=cap)["id"]
    else:
        anak = []
        for a in alamat:
            c = api(f"{uid}/media", image_url=a, is_carousel_item="true")["id"]
            tunggu_siap(c); anak.append(c)
        cid = api(f"{uid}/media", media_type="CAROUSEL", children=",".join(anak), caption=cap)["id"]
    tunggu_siap(cid)
    hasil = api(f"{uid}/media_publish", creation_id=cid)
    mid = hasil["id"]
    link = api_get(mid, fields="permalink").get("permalink", "")
    s = s or {"dilihat": {}, "terbit": {}}
    s["dilihat"][pid] = "terbit"
    s.setdefault("terbit", {})[pid] = {"media_id": mid, "permalink": link,
                                       "waktu": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if hasil.get("config_issue"):
        s["terbit"][pid]["catatan"] = hasil["config_issue"]
    simpan_status(s)
    print(f"Terbit: {link}")
    tulis_keluaran("permalink", link)


JADWAL = os.path.join(os.path.dirname(STATUS), "jadwal.json")


def cmd_jadwal():
    """Unggah satu postingan terjadwal yang waktunya sudah tiba (paling banyak satu per jalan)."""
    if not os.path.exists(JADWAL):
        print("Belum ada jadwal."); return
    daftar = json.load(open(JADWAL, encoding="utf-8"))
    s = muat_status() or {}
    terbit = s.get("terbit", {})
    kini = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for j in sorted(daftar, key=lambda x: x["waktu"]):
        if j["id"] in terbit:
            continue
        if j["waktu"] <= kini:
            print(f"Jadwal {j['waktu']} tiba untuk {j['id']}.")
            cmd_terbitkan(j["id"])
            tulis_keluaran("pid", j["id"])
        else:
            print(f"Berikutnya: {j['id']} pada {j['waktu']}.")
        return
    print("Semua jadwal sudah terbit.")


def cmd_segarkan_token():
    if token_facebook():
        print("Token jenis Facebook (pengguna sistem) tidak perlu diperbarui.")
        return
    r = ambil_json("https://graph.instagram.com/refresh_access_token?" + urllib.parse.urlencode(
        {"grant_type": "ig_refresh_token", "access_token": os.environ["IG_TOKEN"]}))
    keluar = os.environ["IG_TOKEN_OUT"]
    with open(keluar, "w") as h:
        h.write(r["access_token"])
    print(f"Token baru berlaku {int(r.get('expires_in', 0)) // 86400} hari.")


if __name__ == "__main__":
    perintah = sys.argv[1] if len(sys.argv) > 1 else ""
    if perintah == "cek":
        cmd_cek()
    elif perintah in ("siapkan", "perbarui"):
        for pid in sys.argv[2:]:
            cmd_siapkan(pid)
    elif perintah == "terbitkan":
        cmd_terbitkan(sys.argv[2])
    elif perintah == "jadwal":
        cmd_jadwal()
    elif perintah == "periksa":
        cmd_periksa()
    elif perintah == "segarkan-token":
        cmd_segarkan_token()
    else:
        raise SystemExit(__doc__)
