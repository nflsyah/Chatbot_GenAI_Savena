# Kontrak API Gen AI — Savena Petcare (v1)

Untuk tim Full-Stack. Layanan Gen AI **dipanggil dari backend Express** (server-ke-server),
bukan langsung dari browser/React. Swagger interaktif: `GET /docs`.

Base URL lokal: `http://localhost:8000`

## 1. Chat
`POST /api/v1/chat`

Request
```json
{ "message": "Jam buka klinik hari Senin jam berapa?" }
```
- `message`: string, wajib, 1–1500 karakter. Di luar itu → HTTP 422.

Response 200
```json
{
  "answer": "Hari Senin klinik buka pukul 12.00–21.00 WIB ...",
  "status": "success",
  "intent": "info_klinik_jadwal",
  "confidence": 0.49,
  "retrieval_score": 0.38,
  "provider": "gemini"
}
```

| status | Arti | Yang dilakukan FE/BE |
|---|---|---|
| `success` | Dijawab LLM dari knowledge base | tampilkan `answer` |
| `medical` | Keluhan medis / minta obat/dosis | tampilkan `answer` (sudah berisi arahan WA dokter); opsional tampilkan tombol WA |
| `pricing` | Tanya harga | tampilkan `answer` (hanya "mulai dari Rp 35.000" + WA) |
| `out_of_scope` | Di luar topik klinik | tampilkan `answer` |
| `prompt_injection` | Upaya mengubah aturan bot | tampilkan `answer` |
| `knowledge_not_found` | Tidak ada info resmi | tampilkan `answer` (arahan ke WA) |
| `llm_error` | Semua LLM gagal / kuota habis | tampilkan `answer` (pesan gangguan + WA); boleh retry nanti |
| `empty` / `too_long` | Input tidak valid | tampilkan `answer` |
| `output_price_violation` / `output_medical_violation` | Jawaban LLM dibuang oleh validator output | tampilkan `answer` |

Semua status di atas tetap **HTTP 200** dan `answer` selalu siap tampil. Kode HTTP lain:
- `422` — body tidak valid (field `message` hilang / terlalu panjang).
- `500` — error tak terduga (`{"detail":"Internal chatbot error"}`).

Saran untuk Express: timeout 30 detik, simpan `message`, `answer`, `status`, `intent`,
`provider` ke tabel riwayat chat (side quest "riwayat Gen AI tersimpan di database").

## 2. Health
`GET /health`
```json
{ "status": "healthy", "llm_active": ["gemini","ollama"], "llm_skipped": {}, "intent_model_loaded": true }
```
`status: "degraded"` = API hidup tetapi belum ada LLM yang siap (cek `llm_skipped`).

## 3. Contoh curl
```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Alamat klinik di mana?"}'
```

## 4. Contoh pemanggilan dari Express (axios)
```js
const { data } = await axios.post(`${process.env.GENAI_URL}/api/v1/chat`,
  { message: req.body.message }, { timeout: 30000 });
res.json({ reply: data.answer, status: data.status });
```

```
User mengirim pertanyaan
          |
          v
     FastAPI menerima
          |
          v
   Intent Detection
          |
          v
   Retrieval (RAG)
          |
          v
 Apakah informasi ditemukan?
       /       \
     Ya         Tidak
     |            |
     v            v
  Ollama      knowledge_not_found
     |
     v
  Jawaban
```
