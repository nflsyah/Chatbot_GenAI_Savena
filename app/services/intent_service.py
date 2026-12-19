import logging
import os

import joblib

logger = logging.getLogger("savena.intent")


class IntentService:

    EXPECTED_CLASSES = {
        "info_layanan",
        "info_klinik_jadwal",
        "tanya_tarif_layanan",
        "produk_retail",
        "keluhan_medis_darurat",
        "di_luar_konteks",
    }

    def __init__(self, model_path):

        self.model = None
        self.model_path = model_path

        if not os.path.exists(model_path):
            logger.error(
                "Intent artifact tidak ditemukan: %s",
                model_path
            )
            return

        try:
            self.model = joblib.load(model_path)

            classes = set(
                str(c) for c in self.model.classes_
            )

            logger.info(
                "Intent artifact berhasil dimuat | path=%s | classes=%s",
                model_path,
                sorted(classes)
            )

            missing = self.EXPECTED_CLASSES - classes

            if missing:
                logger.warning(
                    "Intent artifact belum memiliki kelas: %s",
                    sorted(missing)
                )

        except Exception:
            logger.exception(
                "Gagal memuat intent artifact: %s",
                model_path
            )
            self.model = None

    def predict(self, text):

        if self.model is None:
            return {
                "intent": "unknown",
                "confidence": 0.0
            }

        probabilities = self.model.predict_proba(
            [text]
        )[0]

        classes = self.model.classes_

        best_idx = probabilities.argmax()

        return {
            "intent": str(classes[best_idx]),
            "confidence": float(probabilities[best_idx])
        }