"""Normalisasi teks chat Indonesia (slang, singkatan, typo, huruf dobel)

Dipakai oleh classifier, retrieval, dan guardrail supaya ketiganya "membaca"
kalimat dengan cara yang sama.
"""
import difflib
import re

SLANG = {
    "brp": "berapa", "brpa": "berapa", "brapa": "berapa", "piro": "berapa", "berapaan": "berapa",
    "jm": "jam", "dmn": "di mana", "dimana": "di mana", "gmn": "bagaimana", "gimana": "bagaimana",
    "ga": "tidak", "gak": "tidak", "gk": "tidak", "nggak": "tidak", "ngga": "tidak", "ora": "tidak",
    "gamau": "tidak mau", "gabisa": "tidak bisa", "udh": "sudah", "udah": "sudah", "msh": "masih",
    "bgt": "banget", "trus": "terus", "kalo": "kalau", "klo": "kalau", "yg": "yang", "dgn": "dengan",
    "sm": "sama", "sblm": "sebelum", "abis": "habis", "byr": "bayar", "pake": "pakai",
    "hrg": "harga", "tarip": "tarif", "senen": "senin", "bukak": "buka", "nomer": "nomor",
    "meng": "kucing", "anabul": "hewan", "asu": "anjing", "kitten": "anak kucing",
    "cat": "kucing", "dog": "anjing", "nitip": "titip", "mandiin": "mandi grooming",
    "kebiri": "steril", "opname": "rawat inap", "sampo": "shampoo", "shampo": "shampoo",
}

DOMAIN_VOCAB = [
    "grooming", "steril", "vaksin", "vaksinasi", "kucing", "anjing", "klinik", "dokter",
    "operasi", "penitipan", "kandang", "alamat", "lokasi", "pembayaran", "vitamin",
    "shampoo", "antibiotik", "muntah", "mencret", "kejang", "savena",
]


def basic_clean(text: str) -> str:
    text = str(text).lower()
    text = re.sub(r"(\w+)2\b", r"\1 \1", text)         
    text = re.sub(r"([a-z])\1{2,}", r"\1", text)       
    text = re.sub(r"[^a-z0-9.]+|(?<!\d)\.|\.(?!\d)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_text(text: str) -> str:
    words = []
    for word in basic_clean(text).split():
        # sufiks posesif: kucingku, anjingnya, kliniknya
        word = re.sub(r"^(kucing|anjing|klinik|dokter|alamat|harga|biaya)(ku|mu|nya|q)$", r"\1", word)
        if word in SLANG:
            word = SLANG[word]
        elif len(word) >= 5 and word not in DOMAIN_VOCAB:
            close = difflib.get_close_matches(word, DOMAIN_VOCAB, n=1, cutoff=0.86)
            word = close[0] if close else word
        words.append(word)
    return " ".join(words)
