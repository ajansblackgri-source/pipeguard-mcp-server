# PipeGuard Receipt Standard & Legal Boundary

## Cryptographic Proof Rules
- **Algorithm:** Ed25519 (EdDSA) via JWS (RFC 7515)
- **Key Rotation:** Multi-KID via `/.well-known/jwks.json` with grace period and instant revocation capability
- **Clock Skew Leeway:** ±30 seconds (NTP synchronized)
- **Zero-Disk Policy:** Incoming sensitive payloads (IBAN, XML, barcode) are purged from RAM immediately in `finally` blocks and never written to disk or plain-text logs.

## Yasal Sınır Metni (Disclaimer)
Teknik Doğrulama Sınırı: PipeGuard, kendisine iletilen verileri diske kaydetmeden yalnızca bellek (RAM) üzerinde deterministik şema, sözdizimi ve canlı ağ/protokol kurallarına göre kontrol eder. Üretilen Ed25519 imzalı makbuz, yalnızca işlemin yapıldığı anda ilgili kuralların teknik olarak sağlandığını veya reddedildiğini belgeler. Bu çıktı bir finansal garanti, ödeme onayı, dolandırıcılık sigortası veya hukuki danışmanlık niteliği taşımaz.
