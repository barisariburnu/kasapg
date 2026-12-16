# KasaPG

KasaPG, Databasus tarafından alınmış PostgreSQL yedeklerinden tek tablo veya şema kurtarmak için Türkçe bir web uygulamasıdır. Kaynak aynı makinede veya SSH üzerinden erişilen ayrı bir sunucuda bulunabilir. Windows, Linux ve macOS üzerinde Linux konteynerleriyle çalışacak şekilde tasarlanmıştır.

**Durum** — Tek operatörlü pilot. Yalnızca güvenilen arşivlerle, kontrollü bir test ortamında kullanın. Proje paketinde gerçek yapılandırma ve yedekler bulunmamalıdır.

## İlk çalıştırma

Linux konteynerleri destekleyen Docker Compose ile proje kökünde çalıştırın. Ek Compose dosyası veya `.env` gerekmez.

```sh
docker compose up -d --build --wait
```

[Yerel paneli açın](http://127.0.0.1:8080). İlk açılışta en az 16 karakterli benzersiz bir parola oluşturun. İlk kurulumu güvenilir bir bilgisayarda hemen tamamlayın. Uygulama yalnızca yerel arabirimde yayımlanır. Uzak sunucuya kurduysanız panele SSH tüneliyle erişin. Paneli doğrudan internete açmayın.

`docker compose stop` ile durdurun, `docker compose start` ile yeniden başlatın. Kalıcı birimleri koruyun. `down -v` profil kayıtlarını, anahtarları ve Docker birimlerindeki verileri silebilir.

## Profiller

1. **Depolama alanları** sekmesinde yerel veya SFTP erişimi seçin. Her alanın dizini, alt dizin seçimi, tarama aralığı ve yeni dosyalar için bekleme süresi ayrıdır. Varsayılan aralık 300 saniye, bekleme 60 saniyedir. Bekleme, dosyanın eksiksiz olduğunu kanıtlamaz. **Bağlantıyı test et** ile bulunan dosya sayısını kontrol edin.
2. **Hedefler** sekmesinde mevcut bir PostgreSQL 16 veritabanını kaydedin. Süper kullanıcı kullanmayın. Hedef rolüne gerekli oluşturma yetkilerini verin. Uzak bağlantılarda sertifika ve sunucu adı doğrulamasını açık tutun. Bağlantıyı sınayarak yazılabilir şemaları görün ve isterseniz varsayılan şemayı seçin.
3. **Kaynaklar** sekmesinde depolamayı, taramada bulunan yedek grubunu ve isteğe bağlı varsayılan hedefi seçin. Bir depolamada birden fazla veritabanı bulunabilir. Eşlenmeyen yedekler tüm kaynaklar görünümünde kalır.
4. **Yedekler** ekranında yedeği açın, şemayı veya tabloyu seçin. **Geri yüklemeyi planla** ile hedefi, yeni adı ve veri kapsamını kontrol edin. Hedefi değiştirebilir veya buradan yeni bir hedef ekleyebilirsiniz. **Prova başlat** seçeneği hedefe yazmaz. Sonucu ve satır sayılarını kontrol ettikten sonra aktarımı onaylayın. Onay 15 dakika geçerlidir ve tek kullanımlıktır.

Hedef düzenlerken boş parola mevcut değeri korur. Bağlantı adresi, kullanıcı, veritabanı veya TLS ayarları değişirse parola yeniden istenir. Kayıtlı parola arayüze dönmez. Kullanılan profili silmeden önce kaynakla ilişkisini kaldırın. Profil değişiklikleri bekleyen onayları geçersiz kılar.

## Docker’ın dosya erişimi

Varsayılan kurulum iki boş Docker birimi bağlar. Konteynerin ana makinedeki dosyalara erişmesi gerekiyorsa yalnızca gerekli dizinleri proje dışında hazırlayın. Aşağıdaki isteğe bağlı değerler sadece Docker'ın hangi dizinleri salt okunur bağlayacağını belirler. Bunları kabukta tanımlayıp aynı `up` komutunu çalıştırın. Sonraki `up` çağrılarında aynı yolları kullanın.

| Docker değişkeni | Konteynerdeki dizin | Kullanım |
|---|---|---|
| `KASAPG_BACKUPS` | `/backups` | Yerel yedeklerin mutlak kök yolu. Profilde kök için alanı boş bırakın veya göreli alt dizin yazın. |
| `KASAPG_PRIVATE` | `/run/private` | Yalnızca KasaPG’ye ayrılmış, erişimi sınırlı özel dosyaların mutlak kök yolu. |

- **SFTP** için özel dizindeki `ssh/` klasörüne özel anahtarı, `known_hosts` dosyasına güvenilir bir kanaldan doğrulanmış sunucu kaydını koyun. Profilde anahtarı seçin ve mutlak uzak dizini girin. Salt okunur, dizinle sınırlı bir hesap kullanın.
- **Şifreli Databasus yedekleri** anahtarsız listelenebilir. İçerik için yetkili anahtarı özel dizindeki `databasus/` klasöründen seçin. **Özel sertifika otoriteleri** için `ca/` kullanın. Tarayıcıya özel anahtar içeriği girmeyin.
- Uzantısız dosya ile aynı adın sonuna eklenen `.metadata` tek kayıt olur. Eksik veya uyumsuz dosyalar nedenleriyle gösterilir. Uzak arşivin tamamı içerik açıldığında ve prova sırasında okunur. Kopya, SQL çıktısı, paket ve hazırlık veritabanları için disk alanı ayırın.

## Kalıcı kayıtlar ve geçiş

Profiller AES-256-GCM ile şifrelenir. Şifreli kayıtlar `scratch`, otomatik üretilen anahtar ve tuzlanmış scrypt parola doğrulayıcısı `profile_keys` biriminde saklanır. Birimleri ayrı ve erişim denetimli yedekleyin. Anahtar kaybı profil kayıtlarını kullanılamaz hâle getirir.

İsteğe bağlı harici anahtar için özel dizinde `profile_key` (32 rastgele bayt), harici profil veritabanı için `profile_database` (tek satırlık libpq bağlantı tanımı) kullanılabilir. Uygulama veritabanında ayrı bir role ve `kasapg_profiles` tablosuna ihtiyaç vardır. Uygulama yetkisi varsa tabloyu oluşturur. Depolama yöntemi değiştiğinde otomatik taşıma yapılmaz.

**Önceki sürümden geçişte** mevcut birimleri ve harici anahtarınızı koruyun. Varsa harici profil deposunu ve aynı anahtarı ilk başlatmadan önce yukarıdaki adlarla bağlayın. Eski ortam değişkenleriyle veya JSON dosyasıyla tanımlanmış bağlantılar otomatik aktarılmaz. Bunları panelden kaydedin. Önceden kaydedilmiş profillerde SSH anahtarını, şifre çözme anahtarını ve özel sertifikayı yeniden seçin.

## Hazırlık ve test

Compose ağ erişimi kapalı PostgreSQL 16 ve PostGIS hazırlık servisini otomatik başlatır. Web uygulaması yalnızca yerel Unix soketiyle bağlanır. Hedef ayrı bir PostgreSQL sunucusudur.

`docker compose --profile demo up -d --build --wait` ek bir PostgreSQL deneme sunucusu başlatır. Ana makineye veritabanı portu açmaz. Yeni kurulumda bu sunucu boştur. Örnek yedek, hedef hesabı ve profiller pakete dahil değildir. Bu servisle çalışırken durdurma ve başlatma komutlarında da `--profile demo` kullanın. `tests/compose.yaml` yalnızca otomatik entegrasyon testlerine aittir.

## Pilot sınırları

- PostgreSQL 16 CUSTOM arşivinden PostgreSQL 16 hedefine, bir şema veya bir tablo. Tam şema için yeni ad gerekir. Yalnızca yapı ve yapı ile veri seçenekleri vardır.
- Seçilen şemanın tanımları geçici veritabanında hazırlanır. Başka şemalara bağlı tanımlar, fonksiyonlar, desteklenmeyen adlar, RLS, bölümleme, büyük nesneler ve karmaşık bağımlılıklar işi engelleyebilir. Filtrelenen liste bağımlılıkların eksiksiz taşınacağını garanti etmez. PostGIS arşivlerinde hedefte de PostGIS aranır.
- Tek etkin oturum ve tek arka plan işi vardır. Kalıcı iş kuyruğu, iş iptali, çok kullanıcılı roller, ikinci onay, uzun süreli denetim ve otomatik kesinti kurtarması henüz yoktur. Tarayıcının kapatılması çalışan işi durdurmaz. Yeniden başlatmada bekleyen planlar geçersiz olur.
- Çalışma alanı ayrı bir Docker birimidir. Açılmış yedek ve SQL dosyaları geçici olarak burada bulunabilir. Şifreli disk kullanın. Normal akışta dosyalar temizlenir. Ani kapanma sonrasında çalışma alanını ve hazırlık sunucusunu yetkili yönetici kontrol etmelidir. İş geçmişi yalnızca işlem türü, zaman ve sonucu saklar.
- KasaPG bir arşiv güvenlik tarayıcısı değildir. Kaynağı doğrulanmamış yedekleri çalıştırmayın. Üretime açmadan önce [proje planındaki](PROJE_PLANI.md) işletim ve güvenlik kabul ölçütlerini tamamlayın.

[Geliştirme rehberi](docs/GELISTIRME.md) · [Mimari](docs/MIMARI.md) · [Karar kayıtları](docs/KARARLAR.md) · [AI ajan rehberi](AGENTS.md)
