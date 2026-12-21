# PipeGuard Error Codes (RFC 9457 - application/problem+json)

| HTTP | error_code | Anlamı | Kurumsal Mesaj |
| :--- | :--- | :--- | :--- |
| 400 | ERR_FORMAT_INVALID | Fail-Fast lokal kontrol hatası (dış ağa çıkılmadı) | İstek biçimi veya şema standardı doğrulanamadı. Veri bellekten temizlendi. |
| 413 | ERR_PAYLOAD_LIMIT | XML > 2 MB veya etiket derinlik sınırı aşıldı | Güvenlik politikası gereği maksimum veri veya yapı derinliği sınırı aşıldı. |
| 422 | ERR_RULE_REJECTED | Kural doğrulaması geçemedi | Deterministik doğrulama kuralları sağlanamadı; işlem onaylanmadı. |
| 429 | ERR_RATE_LIMIT | Token Bucket hız sınırı aşıldı | Sistem bütünlüğünü korumak adına geçici hız sınırı uygulandı. |
| 503 | ERR_GUARD_FAIL_CLOSED | Tüm yedek DNS/dış kaynaklar yanıt vermedi | Doğrulama bütünlüğünü riske atabilecek dış kaynak kesintisi tespit edildi. Olasılıksal onay vermemek için işlem deterministik olarak durduruldu ve veri bellekten temizlendi. |

## 503 Fail-Closed Response Example
{
  "type": "[https://usepipeguard.com/errors/guard-fail-closed](https://usepipeguard.com/errors/guard-fail-closed)",
  "title": "Deterministic Fail-Closed Intervention",
  "status": 503,
  "error_code": "ERR_GUARD_FAIL_CLOSED",
  "detail": "Doğrulama bütünlüğünü riske atabilecek dış kaynak kesintisi tespit edildi. Olasılıksal onay vermemek için işlem deterministik olarak durduruldu ve veri bellekten temizlendi.",
  "instance": "/v1/verify/<request_id>",
  "policy": "zero-retention-fail-closed",
  "proof_status": "UNVERIFIED_SAFE_HALT",
  "retry_after_seconds": 30
}
