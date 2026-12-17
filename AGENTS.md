# KasaPG için geliştirme rehberi

KasaPG, Databasus PostgreSQL yedeklerini kataloglayan ve operatörün seçtiği nesneleri ayrı bir hedefe kurtaran Türkçe web uygulamasıdır. Yedekleri oluşturmak, döndürmek ve silmek Databasus’un sorumluluğundadır.

## Önce oku

1. [README](README.md) kurulumu, çalışır özellikleri ve bilinen sınırları açıklar.
2. [Mimari](docs/MIMARI.md) veri akışını, güven sınırlarını ve modülleri tarif eder.
3. [Geliştirme](docs/GELISTIRME.md) test komutlarını ve değişiklik kontrol listesini içerir.
4. [Karar kayıtları](docs/KARARLAR.md) mevcut tercihlerin gerekçelerini içerir.
5. [Proje planı](PROJE_PLANI.md) hedef kapsamdır. Bir özelliği tamamlanmış saymadan önce kodu ve testlerini kontrol et.

## Değişmez güvenlik kuralları

- Depo kökünde gerçek üretim yedeği bulunabilir. Testlerde sentetik örnek üret. Gerçek veriyi, arşiv içeriğini, anahtarı, .env dosyasını, özel anahtarları veya bağlantı dizelerini sürüm kontrolüne, Docker imajına, loga ve ekran görüntüsüne taşıma. Genel bir dosya ekleme komutu kullanmadan önce dosya listesini incele.
- Yerel ve SFTP kaynakları salt okunur tut. SSH sunucu kimliğini doğrula. Bilinmeyen anahtarı otomatik kabul etme. Kullanıcı girdisinden dosya yolu, uzak komut veya bağlantı dizesi oluşturma.
- Databasus anahtarı yalnızca çalışma zamanında dosyadan okunur. Bir AES-GCM doğrulama hatasında tüm çıktıyı reddet ve temizle. Salt, IV ve anahtar API yanıtına giremez.
- Yüklenen SSH özel anahtarı ve profil parolası yalnızca kayıt, değişiklik veya test isteğinde alınır. Yanıtlarda ve doğrulama hatalarında asla geri gönderme. Kayıtlı parolayı farklı bağlantı noktasına taşıma. Profil değişikliği onayları geçersiz kılmalı. Profil deposu ve anahtarını ayrı koru.
- Seçim, sunucunun tanıdığı dosya ve nesne kimliğine bağlanır. Onay, tek bir hedef ve paket için geçerlidir. Belirsiz eşleşmeyi, kapsam genişlemesini ve mevcut nesne çakışmasını engelle.
- Hedef rolünün süper kullanıcı yetkisini PostgreSQL üzerinden denetle. Profil kaydı ve aktarım onaylarını ayrı tut. TLS ayarını otomatik düşürme. Bağlantı hatalarında sunucunun ham yanıtını gösterme.
- Hedefte mevcut nesneyi silme, değiştirme veya boşaltma. Kaynak yedeğini doğrudan hedefte çalıştırma. Yalnızca güvenilen arşivlerle çalış. Geçici veritabanı temizliği sadece o işin ürettiği isimle ve hazırlık sunucusunda gerçekleşebilir.
- SQL değerlerini parametrele, nesne adları için psycopg.sql.Identifier kullan. PostgreSQL araçlarını argüman listesiyle ve kabuksuz başlat. Ham stderr, SQL veya satır değerlerini operatöre gösterme.
- İşletim ortamına kurulum, gerçek anahtar erişimi ve gerçek hedefe yazma ayrı operasyonlardır. Geliştirme ve test için bunlara ihtiyaç yoktur.

## Çalışma düzeni

- İlgili modülü, çağıran kodu ve testlerini oku. Küçük, görevle sınırlı değişiklik yap. Başkasının değişikliklerini koru.
- Python 3.13+, UTF-8, tipik Python adlandırması, kullanıcıya açık metinlerde Türkçe kullan. Yeni bağımlılığı gerekçelendir ve uyumlu sürümünü sabitle.
- Hata düzeltirken önce hatayı gösteren bir test ekle. Yerel ve SFTP için ortak davranış sözleşmesini koru. Desteklenmeyen nesneyi sessizce atlama.
- Depolama, tarama ve hedef ayarlarını profil modeli ve arayüzde birlikte yönet. Compose yalnızca servisleri, erişim sınırlarını ve disk bağlantılarını tanımlar. README’yi güncel tut. API değişince arayüz ve negatif testler de güncellenir. Mimari karar değişince karar kaydı ekle.
- Arayüz kaynakları `frontend/src/` altındadır. shadcn bileşenlerini `components/ui/` içinde, ortak istek ve yanıt tiplerini `lib/api.ts` içinde tut. Göreli yolları koru. Derlenmiş çıktıyı depoya ekleme.
- Teslimden önce [doğrulama adımlarını](docs/GELISTIRME.md) çalıştır. Geçen, başarısız olan ve çalıştırılmayan testleri ayır. Prova, katalog okuma ve gerçek hedefe aktarım farklı sonuçlardır.
