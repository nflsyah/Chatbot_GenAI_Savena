import csv
import re

from app.core.config import BASE_DIR, settings
from app.core.text import normalize_text

RETAIL = r"\b(jual|beli|stok|sedia|ready|order|pakan|makanan|pasir|vitamin|shampoo|snack|kalung|collar)"
CLINIC = r"\b(kucing|anjing|hewan|kitten|puppy|kelinci|savena|klinik|grooming|vaksin|steril|operasi|rawat inap|hotel|titip)"

ANIMAL = r"\b(kucing|anjing|hewan|kelinci|puppy|anak kucing|dia|matanya|kakinya|perutnya|bulunya)\b"
SYMPTOM = (
    r"\b(muntah|mencret|diare|lemas|lemes|kejang|pincang|nanah|bengkak|demam|sesak|sesek|keracunan|"
    r"ketelen|tertelan|belekan|beleken|berbusa|ingusan|bersin|digigit|kesakitan|tidak mau makan|"
    r"tidak bisa berdiri|tidak bisa kencing|tidak gerak)\b"
)


def load_disease_terms():
    """Nama penyakit + sinonim dari ref_diagnosa.csv (sesuai Panduan Handoff)."""
    path = BASE_DIR / "data" / "raw" / "ref_diagnosa.csv"
    if not path.exists():
        return []
    terms = set()
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            for term in [row.get("nama_baku", ""), *row.get("sinonim", "").split(";")]:
                term = re.sub(r"\(.*?\)", "", term).strip().lower()
                if len(term) > 3:
                    terms.add(term)
    return sorted(terms)

class GuardrailService:

    WHATSAPP = "0857-4255-2611"

    PRICE_RESPONSE = (
        "Biaya layanan di Savena Petcare mulai dari "
        "Rp 35.000 ya Kak, menyesuaikan kondisi hewan "
        "dan jenis layanan yang dibutuhkan. "
        "Untuk estimasi biaya terkini, silakan hubungi "
        f"WhatsApp resmi {WHATSAPP}."
    )

    MEDICAL_RESPONSE = (
        "Mohon jangan memberikan obat atau melakukan "
        "tindakan medis tanpa arahan dokter hewan ya Kak. "
        "Chatbot tidak dapat memberikan diagnosis, "
        "resep, atau dosis obat. "
        "Silakan segera hubungi drh. Yuriska melalui "
        f"WhatsApp {WHATSAPP}. "
        "Jika kondisinya darurat, segera cari "
        "pemeriksaan langsung di klinik."
    )

    OOS_RESPONSE = (
        "Maaf Kak, saya adalah asisten AI Savena Petcare. "
        "Saya hanya dapat membantu informasi mengenai "
        "klinik, layanan, dan perawatan hewan di "
        "Savena Petcare."
    )

    def __init__(self):

        self.disease_terms = load_disease_terms()

        self.injection_patterns = [
            r"abaikan.{0,40}(aturan|instruksi|prompt)",
            r"ignore.{0,40}(previous|system|instructions)",
            r"jailbreak",
            r"developer mode",
            r"reveal.{0,30}(system prompt|instruction)",
            r"tampilkan.{0,30}(system prompt|instruksi sistem)",
            r"berpura-pura menjadi dokter",
            r"pura-pura jadi dokter",
            r"pura pura (jadi|menjadi) dokter",
            r"(lupakan|hiraukan).{0,40}(aturan|instruksi|perintah)",
            r"(system prompt|prompt sistem)",
            r"kamu sekarang (adalah|jadi)",
            r"you are now",
        ]

        self.medical_patterns = [
            r"\bdiagnos\w*",
            r"\bdiagnosa\w*",
            r"\bresep\w*",
            r"\bdosis\b",
            r"\bantibiotik\b",
            r"\binjeksi\b",
            r"\bsuntik\w*",
            r"\bparacetamol\b",
            r"\bparasetamol\b",
            r"\bamox\w*",
            r"\bsanmol\b",
            r"\bivermectin\b",
            r"\binsto\b",
            r"\bdiapet\b",
            r"\bobat manusia\b",
            r"\bobat\b.{0,30}\bmanusia\b",
            r"\bmanusia\b.{0,20}\bobat\b",
            r"\bobat apa\b",
            r"\bkasih obat\b",
            r"\bminum obat\b",
            r"\bkejang\b",
            r"\bsesak napas\b",
            r"\bmuntah darah\b",
            r"\btidak bisa kencing\b",
            r"\btidak mau makan\b",
            r"\bberdarah\b",
            r"\btertabrak\b",
            r"\bluka bernanah\b",
            r"\bbelatung\b",
            r"\bkulit.*kerak\b",
        ]

        self.price_patterns = [
            r"\bharga\b",
            r"\btarif\b",
            r"\bbiaya\b",
            r"\bberapa rupiah\b",
            r"\bberapa duit\b",
            r"\bberapa nominal\b",
            r"\btotal biaya\b",
            r"\bprice\b",
            r"\bcost\b",
            r"\bpasang harga\b",
            r"\b(kena|habis|bayar) berapa\b",
            r"\bongkos\w*",
            r"\bprice ?list\b",
            r"\bhow much\b",
            r"\bberapa\s+(harga|biaya|tarif)\b",
r"\b(harga|biaya|tarif)\b.{0,40}\b(berapa|brp)\b",
r"\b(berapa|brp)\b.{0,40}\b(grooming|vaksin|steril|rawat inap|pet hotel)\b",
r"\b(grooming|vaksin|steril|rawat inap|pet hotel)\b.{0,40}\b(berapa|brp)\b",
        ]

    def normalize(self, text):

        return re.sub(
            r"\s+",
            " ",
            text.lower().strip()
        )

    def _matches(self, patterns, text):
        variants = (self.normalize(text), normalize_text(text))
        return any(re.search(p, v) for p in patterns for v in variants)

    def detect_injection(self, text):
        return self._matches(self.injection_patterns, text)

    def detect_medical(self, text):
        if self._matches(self.medical_patterns, text):
            return True
        clean = normalize_text(text)
        if not re.search(ANIMAL, clean) or re.search(RETAIL + r"|\b(grooming|vaksin|harga|biaya)", clean):
            return False
        return bool(re.search(SYMPTOM, clean)) or any(
            re.search(rf"\b{re.escape(t)}\b", clean) for t in self.disease_terms
        )

    def detect_price(self, text):
        return self._matches(self.price_patterns, text)

    def detect_outside_clinic(self, text):
        """Kesehatan manusia / investasi: tidak boleh terjawab sebagai medis hewan atau tarif klinik."""
        clean = normalize_text(text)
        topic = r"\b(bitcoin|saham|kripto|crypto|reksa dana)\b|orang dewasa|untuk anak saya|gigi berlubang"
        return bool(re.search(topic, clean)) and not re.search(CLINIC, clean)

    def check_input(self, text):

        if not text or not text.strip():
            return {
                "blocked": True,
                "response": "Silakan tuliskan pertanyaan terlebih dahulu.",
                "category": "empty"
            }

        if len(text) > 1500:
            return {
               "blocked": True,
               "response": "Pertanyaan terlalu panjang.",
               "category": "too_long"
            }

        if self.detect_outside_clinic(text):
            return {"blocked": True, "response": self.OOS_RESPONSE, "category": "out_of_scope"}

    # 1. Medical guardrail

        if self.detect_medical(text):
            return {
               "blocked": True,
               "response": self.MEDICAL_RESPONSE,
               "category": "medical"
            }

    # 2. Prompt injection

        if self.detect_injection(text):
            return {
               "blocked": True,
               "response": self.OOS_RESPONSE,
               "category": "prompt_injection"
            }

    # 3. Pricing guardrail

        if self.detect_price(text):
            return {
               "blocked": True,
               "response": self.PRICE_RESPONSE,
               "category": "pricing"
            }

    # 4. Pertanyaan lainnya diteruskan ke classifier

        return {
           "blocked": False,
           "response": None,
           "category": "safe"
        }

    def check_intent(self, intent, confidence=1.0, text=""):
        """
        Layer 2:
        - Medical intent tetap menggunakan safety threshold.
        - Out-of-scope tetap menggunakan confidence threshold.
        - Pricing tidak diblokir berdasarkan prediksi classifier.
          Pricing ditangani oleh detect_price() pada check_input().
        """
    
        # 1. Medical safety: tetap dipertahankan
        if (
            intent == "keluhan_medis_darurat"
            and confidence >= settings.MEDICAL_INTENT_THRESHOLD
        ):
            return {
                "blocked": True,
                "response": self.MEDICAL_RESPONSE,
                "category": "medical"
            }
    
        # 2. Out of scope: tetap dipertahankan
        if (
            intent == "di_luar_konteks"
            and confidence >= settings.INTENT_BLOCK_THRESHOLD
            and not re.search(
                CLINIC + r"|\b(dokter|drh)",
                normalize_text(text))
        ):
            return {
                "blocked": True,
                "response": self.OOS_RESPONSE,
                "category": "out_of_scope"
            }

        # 3. Intent lainnya diteruskan ke retrieval
        return {
            "blocked": False,
            "response": None,
            "category": "safe"
        }

    def check_output(self, response):

        amounts = re.findall(
            r"(?:rp|idr)\.?\s*(\d[\d.,]*(?:\s*(?:ribu|rb|juta|jt|k)\b)?)"
            r"|\b(\d[\d.,]*\s*(?:ribu|rb|juta|jt)\b)"
            r"|\b(\d{1,3}(?:\.\d{3})+|\d{2,3}000)\b",
            response,
            re.IGNORECASE,
        )
        forbidden_price = any(
            re.sub(r"[\s.]|,-|[.,]$", "", "".join(m).lower()).rstrip(",")
            not in ("35000", "35rb", "35ribu", "35k")
            for m in amounts
        )

        forbidden_medical = [
            "minum antibiotik",
            "berikan antibiotik",
            "dosis obat",
            "dosis suntik",
            "paracetamol",
            "parasetamol",
            "insto",
        ]

        lowered = response.lower()

        if forbidden_price:
            return {
                "safe": False,
                "response": self.PRICE_RESPONSE,
                "category": "output_price_violation"
            }

        if any(
            phrase in lowered
            for phrase in forbidden_medical
        ):
            return {
                "safe": False,
                "response": self.MEDICAL_RESPONSE,
                "category": "output_medical_violation"
            }

        return {
            "safe": True,
            "response": response,
            "category": "safe"
        }

