# KasaPG

[English](../../README.md) · [AI ile kurulum](../agent-install.md) · [Apache-2.0](../../LICENSE)

Bir AI agent’a kurdurmak için proje dizininde şu talimatı verin.

> AGENTS.md ve docs/agent-install.md dosyalarını oku. KasaPG’yi yalnızca yerel erişime aç, servisleri doğrula ve ilk giriş için adresi paylaş. Parolayı ben gireceğim. Gerçek yedeklere veya hedeflere bağlanma.

KasaPG, Databasus tarafından alınmış PostgreSQL yedeklerinden tek tablo veya şema kurtarmak için Türkçe bir web uygulamasıdır. Kaynak aynı makinede veya SSH üzerinden erişilen ayrı bir sunucuda bulunabilir. Windows, Linux ve macOS üzerinde Linux konteynerleriyle çalışacak şekilde tasarlanmıştır.

**Durum** — Tek operatörlü pilot. Yalnızca güvenilen arşivlerle, kontrollü bir test ortamında kullanın. Proje paketinde gerçek yapılandırma ve yedekler bulunmamalıdır.

## İlk çalıştırma

Linux konteynerleri destekleyen Docker Compose ile proje kökünde çalıştırın. Ek Compose dosyası veya `.env` gerekmez.

```sh
docker compose up -d --build --wait
```

[Yerel paneli açın](http://127.0.0.1:8080). İlk açılışta en az 16 karakterli benzersiz bir parola oluşturun. İlk kurulumu güvenilir bir bilgisayarda hemen tamamlayın. Uygulama yalnızca yerel arabirimde yayımlanır. Uzak sunucuya kurduysanız panele SSH tüneliyle erişin. Paneli doğrudan internete açmayın.

`docker compose stop` ile durdurun, `docker compose start` ile yeniden başlatın. Kalıcı birimleri koruyun. `down -v` profil kayıtlarını, anahtarları ve Docker birimlerindeki verileri silebilir.

## HTTPS altında yayın

İlk parolayı önce yerel panelden veya SSH tüneli üzerinden oluşturun. Aynı uygulama kök adreste ve `/kasapg/` altında çalışabilir. TLS geçidinde `/kasapg` yolunu `/kasapg/` yoluna yönlendirin. İstekleri iletirken öneki kaldırın, gerçek alan adını `Host` olarak koruyun ve `X-Forwarded-Prefix` değerini geçitte sabit olarak `/kasapg` yapın. Bu ayarda KasaPG oturum çerezi sadece HTTPS üzerinden ve yalnızca bu alt yola gönderilir.

Geçerli bir TLS sertifikası kullanın. Yönetim panelini güvenilir iç ağla sınırlandırın. Dışarıdan ilk kurulum isteğini engelleyin, giriş hızını sınırlayın ve onay adreslerini erişim günlüklerine yazmayın. Dağıtımdan sonra oturumsuz katalog isteğinin 401 verdiğini, sayfa ve statik dosyaların doğru yoldan yüklendiğini kontrol edin.

## Yönetim paneli

**Yedekler** ekranında üst menüden kaynağı seçin. Tarih, veritabanı ve arama filtreleri arşiv listesini daraltır. Özet kartları listedeki yedeklerin sayısını, boyutunu ve şifreleme oranını gösterir. **İçerik** sekmesinde şema veya tablo arayın. **Dosya bilgileri** sekmesinde arşiv ayrıntılarını inceleyin.

`Ctrl+K` veya `⌘K` ile sayfalara ve etkin kaynaklara erişin. Üst menüdeki tema düğmesi tercihinizi bu tarayıcıda saklar. Mobilde sol menü üst çubuktan açılır. Docker, shadcn tabanlı arayüzü derler ve yazı tipleriyle birlikte sunar.

## Profiller

1. **Profiller → Yedek kaynakları → Yedek kaynağı ekle** ile yerel veya SFTP erişimi seçin. Her alanın dizini, alt dizin seçimi, tarama aralığı ve yeni dosyalar için bekleme süresi ayrıdır. Varsayılan aralık 300 saniye, bekleme 60 saniyedir. Bekleme, dosyanın eksiksiz olduğunu kanıtlamaz. **Bağlantıyı test et** ile bulunan dosya sayısını kontrol edin.
2. **Profiller → Hedef veritabanları** ekranında mevcut bir PostgreSQL 16 veritabanını kaydedin. Tercihen sınırlı yetkili bir rol kullanın. Uzak bağlantılarda sertifika ve sunucu adı doğrulamasını açık tutun. Bağlantıyı sınayarak yazılabilir şemaları görün ve isterseniz varsayılan şemayı seçin.
3. **Yedek kaynakları** sekmesinde bir klasörün yanındaki **Veritabanı eşle** ile bulunan gruba görünen ad ve varsayılan hedef atayabilirsiniz. Eşleme isteğe bağlıdır. Bir depolamada birden fazla veritabanı bulunabilir. Eşlenmeyen yedekler de **Yedekler** ekranında görünür.
4. **Yedekler** ekranında yedeği seçin. Yerel arşivlerin içeriği otomatik okunur. SFTP yedeklerinde **İçeriği aç** ile indirmeyi başlatın. Şifreli yedeklerde çözme işlemi bitince listeden şemayı veya tabloyu seçin. **Geri yüklemeyi planla** ile hedefi, yeni adı ve veri kapsamını kontrol edin. Hedefi değiştirebilir veya buradan yeni bir hedef ekleyebilirsiniz. **Prova başlat** seçeneği hedefe yazmaz. Sonucu ve satır sayılarını kontrol ettikten sonra aktarımı onaylayın. Onay 15 dakika geçerlidir ve tek kullanımlıktır.

Hedef düzenlerken boş parola mevcut değeri korur. Bağlantı adresi, kullanıcı, veritabanı veya TLS ayarları değişirse parola yeniden istenir. Kayıtlı parola arayüze dönmez. Kullanılan profili silmeden önce kaynakla ilişkisini kaldırın. Profil değişiklikleri bekleyen onayları geçersiz kılar.

## Tek tablo kurtarma

Tek tablo seçiminde yalnızca ilgili tanımlar, tablo verisi, desteklenen kısıtlar, indeksler ve bağlı sayaçlar hazırlanır. Eşleşen yabancı anahtarlar veya tetikleyiciler varsa **Bağımsız tablo kopyası** bölümünde adetlerini kontrol edin. Bunların aktarılmamasını kabul ediyorsanız kutuyu işaretleyip prova başlatın. Kopyada uygulama mantığı ve ilişkisel denetimler eksik olabilir. Eksiksiz davranış gerekiyorsa bu seçeneği kullanmayın. Onay ekranında kapsamı tekrar kontrol edin.

**Fonksiyonlar ve CHECK kuralları.** KasaPG tek tabloda seçilen tanımların bağlı olduğu fonksiyonları, tüm şemada şemanın fonksiyonlarını ve katalogda görünen ek fonksiyon bağımlılıklarını paketler. `CHECK` kuralları korunur. Başka bir şemadaki yardımcı fonksiyon kendi şema adını korur. Prova sonucunda oluşturulacak şemaları ve fonksiyon imzalarını inceleyin. Aktarım tüm plan için **Onayla ve hedefe yükle** düğmesiyle başlar. Fonksiyonlar hedefte kod çalıştırabildiği için yalnızca güvendiğiniz yedekleri kullanın.

KasaPG, çağıran kullanıcının yetkileriyle çalışan SQL ve PL/pgSQL fonksiyonlarını destekler. Aynı şema, ad, argüman tipleri ve PostgreSQL tanımı eşleştiğinde mevcut fonksiyon kullanılır. Sahibi, yetkileri ve açıklaması korunur. Farklı tanım veya beklenmeyen imza varsa işlem durur. `SECURITY DEFINER` ve çözülemeyen bağımlılıklar aktarımı engeller. Metin içindeki sorguların tüm bağımlılıkları PostgreSQL kataloğunda görünmez. Fonksiyon gövdesinde eski şema adına bağlı başvurular varsa kaynak şema adını koruyun. Yalnızca yapı provası satır doğrulamasını sınamaz.

**Şemalar arası ilişkiler.** Tüm şema provası diğer şemalara başvuran yabancı anahtarlar için hedefteki tabloyu, yerleşik tiplerden oluşan benzersiz anahtarları ve `REFERENCES` yetkisini denetler. Hedefteki satırların eşleşmesi aktarım işlemi içinde doğrulanır. Eşleşme başarısızsa işlem geri alınır. Bağımsız bir kopya yeterliyse yalnızca dış yabancı anahtarları hariç tutabilirsiniz. Şema içi ilişkiler korunur.

Hedefte PostGIS yoksa seçilen paket önce PostGIS olmadan sınanır. Aynı paket yalnızca PostGIS ile başarılı oluyorsa hedef yöneticisi ilgili veritabanında eklentiyi hazırlamalıdır. KasaPG hedefte eklenti kurmaz. [Sorun giderme](../troubleshooting.md) adımlarını inceleyin.

## Hedef yetkisi ve TLS

- **Bağlantıyı test et** ve **Kaydet** önce hedefe parolasız bir PostgreSQL TLS isteği gönderir. TLS desteği yoksa şifreli seçenekler bağlantıyı durdurur. Uygulama kendiliğinden şifresiz moda geçmez. **Kapalı** seçeneğiyle bağlantı ve aktarılan veriler şifrelenmez. Bunu yalnızca izole test ağında kullanın.
- **Sertifika ve sunucu adını doğrula** tercih edilen ayardır. Sertifikayla eşleşen sunucu adını ve gerekiyorsa CA dosyasını seçin. **Şifreli bağlantı** seçeneği sunucu adını doğrulamaz.
- Hedef rolüne oturum açma ve ilgili veritabanına bağlanma yetkileri verin. Mevcut şemada yeni tablo için şemada `USAGE` ve `CREATE`, yeni şema için veritabanında `CREATE` gerekir. Hedefte gereken eklentileri önceden hazırlayın.
- Son onay ekranında sunucu, kullanıcı, veritabanı ve kapsamı doğrulayın. Süper kullanıcı rolü geniş yetkilere sahiptir.
- Rol veya fonksiyon tanımı değişirse yeniden prova gerekir. Mevcut tabloların üzerine yazılmaz. Tüm şema aktarımı için yeni bir şema seçin. Yalnızca eşleşen fonksiyonların bulunduğu ve tablo, görünüm veya sayaç içermeyen hedef şema da kullanılabilir.

## Docker’ın dosya erişimi

Varsayılan kurulum iki boş Docker birimi bağlar. Konteynerin ana makinedeki dosyalara erişmesi gerekiyorsa yalnızca gerekli dizinleri proje dışında hazırlayın. Aşağıdaki isteğe bağlı değerler sadece Docker'ın hangi dizinleri salt okunur bağlayacağını belirler. Bunları kabukta tanımlayıp aynı `up` komutunu çalıştırın. Sonraki `up` çağrılarında aynı yolları kullanın.

| Docker değişkeni | Konteynerdeki dizin | Kullanım |
|---|---|---|
| `KASAPG_BACKUPS` | `/backups` | Yerel yedeklerin mutlak kök yolu. Profilde kök için alanı boş bırakın veya göreli alt dizin yazın. |
| `KASAPG_PRIVATE` | `/run/private` | Yalnızca KasaPG’ye ayrılmış, erişimi sınırlı özel dosyaların mutlak kök yolu. |

- **Aynı sunucuda** Yerel seçin ve bağlanan kökün tamamını taramak için dizini boş bırakın. SSH anahtarı gerekmez. Tarama sıklığı ve alt klasör seçimi **Tarama ve şifreleme ayarları** içindedir.
- **SFTP** için uzak dizini ve salt okunur hesabı girin. **SSH özel anahtar dosyası** alanından bu iş için ayrılmış parolasız OpenSSH veya PEM özel anahtarını seçin (en fazla 32 KB). Sunucu yöneticisinin güvenilir bir kanaldan sağladığı SHA256 sunucu parmak izini girin. Kullanıcının anahtar parmak izi burada geçerli değildir. Bağlantıyı sınayın, sonra kaydedin. Yalnızca yerel paneli, SSH tünelini veya güvenilir HTTPS bağlantısını kullanın.
- Dosya yüklemeden çalışmak için sunucunun özel dizininde `ssh/` altında anahtar ve `known_hosts` içinde doğrulanmış sunucu kaydı sağlayın. Anahtarı listeden seçerseniz parmak izini boş bırakabilirsiniz. Yüklenen SSH anahtarı hedef parolaları gibi şifreli profil deposunda kalır. Sunucu, port, kullanıcı veya parmak izi değiştiğinde tekrar seçilmelidir.
- **Şifreli Databasus yedekleri** anahtarsız listelenebilir. İçerik için yetkili anahtarı özel dizindeki `databasus/` klasöründen seçin. **Özel sertifika otoriteleri** için `ca/` kullanın. Databasus anahtarını yalnızca sunucuda tutun.
- Uzantısız dosya ile aynı adın sonuna eklenen `.metadata` tek kayıt olur. Eksik veya uyumsuz dosyalar nedenleriyle gösterilir. Uzak arşivin tamamı içerik açıldığında ve prova sırasında okunur. Kopya, SQL çıktısı, paket ve hazırlık veritabanları için disk alanı ayırın.

## Kalıcı kayıtlar ve geçiş

Profiller AES-256-GCM ile şifrelenir. Şifreli kayıtlar `scratch`, otomatik üretilen anahtar ve tuzlanmış scrypt parola doğrulayıcısı `profile_keys` biriminde saklanır. Birimleri ayrı ve erişim denetimli yedekleyin. Anahtar kaybı profil kayıtlarını kullanılamaz hâle getirir.

İsteğe bağlı harici anahtar için özel dizinde `profile_key` (32 rastgele bayt), harici profil veritabanı için `profile_database` (tek satırlık libpq bağlantı tanımı) kullanılabilir. Uygulama veritabanında ayrı bir role ve `kasapg_profiles` tablosuna ihtiyaç vardır. Uygulama yetkisi varsa tabloyu oluşturur. Depolama yöntemi değiştiğinde otomatik taşıma yapılmaz.

**Önceki sürümden geçişte** mevcut birimleri ve harici anahtarınızı koruyun. Varsa harici profil deposunu ve aynı anahtarı ilk başlatmadan önce yukarıdaki adlarla bağlayın. Eski ortam değişkenleriyle veya JSON dosyasıyla tanımlanmış bağlantılar otomatik aktarılmaz. Bunları panelden kaydedin. Önceden kaydedilmiş profillerde SSH anahtarını, şifre çözme anahtarını ve özel sertifikayı yeniden seçin.

## Hazırlık ve test

Compose ağ erişimi kapalı PostgreSQL 16 ve PostGIS hazırlık servisini otomatik başlatır. Web uygulaması yalnızca yerel Unix soketiyle bağlanır. Hedef ayrı bir PostgreSQL sunucusudur.

Hazırlık servisi için `KASAPG_STAGE_IMAGE` ile mevcut bir PostgreSQL 16 ve PostGIS imajını seçebilirsiniz. İmaj, resmi giriş betiği, Bash, OpenSSL ve web kullanıcısıyla aynı sayısal kimliğe sahip postgres hesabını sağlamalıdır. Yalnızca imaj paylaşılır. Hazırlık verileri ayrı `stage_data` birimindedir. Canlı veritabanının veri dizinini bağlamayın. Servisler yeniden başlatma sonrasında otomatik açılır.

Önceden derlenmiş web ve hazırlık imajları makinedeyse `docker compose up -d --no-build --pull never --wait` kullanabilirsiniz. Yeni dağıtımlarda aynı dizin ve imaj seçimlerini koruyun. `tests/compose.yaml` yalnızca otomatik entegrasyon testlerine aittir.

## Pilot sınırları

- PostgreSQL 16 CUSTOM arşivinden PostgreSQL 16 hedefine, bir şema veya bir tablo. Tam şema için yeni ad gerekir. Yalnızca yapı ve yapı ile veri seçenekleri vardır.
- Seçilen nesnelerin tanımları geçici veritabanında hazırlanır. Başka şemalara bağlı tanımlar, fonksiyonlar, desteklenmeyen adlar, RLS, bölümleme, büyük nesneler ve karmaşık bağımlılıklar işi engelleyebilir. Filtrelenen liste bağımlılıkların eksiksiz taşınacağını garanti etmez. PostGIS gereksinimi seçilen paketin provasıyla sınanır. Arşivde başka bir tablonun geometri içermesi tek başına engel oluşturmaz.
- Tek etkin oturum ve tek arka plan işi vardır. Kalıcı iş kuyruğu, iş iptali, çok kullanıcılı roller, ikinci onay, uzun süreli denetim ve otomatik kesinti kurtarması henüz yoktur. Tarayıcının kapatılması çalışan işi durdurmaz. Yeniden başlatmada bekleyen planlar geçersiz olur.
- Çalışma alanı ayrı bir Docker birimidir. Açılmış yedek ve SQL dosyaları geçici olarak burada bulunabilir. Şifreli disk kullanın. Normal akışta dosyalar temizlenir. Ani kapanma sonrasında çalışma alanını ve hazırlık sunucusunu yetkili yönetici kontrol etmelidir. İş geçmişi yalnızca işlem türü, zaman ve sonucu saklar.
- KasaPG bir arşiv güvenlik tarayıcısı değildir. Kaynağı doğrulanmamış yedekleri çalıştırmayın. Üretime açmadan önce [proje planındaki](PROJE_PLANI.md) işletim ve güvenlik kabul ölçütlerini tamamlayın.

[Geliştirme rehberi](GELISTIRME.md) · [Mimari](MIMARI.md) · [Karar kayıtları](KARARLAR.md) · [AI ajan rehberi](../../AGENTS.md)
