# KasaPG

KasaPG, Databasus tarafından alınmış PostgreSQL yedeklerinden tek tablo veya şema kurtarmak için Türkçe bir web uygulamasıdır. Kaynak aynı makinede veya SSH üzerinden erişilen ayrı bir sunucuda bulunabilir. Windows, Linux ve macOS üzerinde Linux konteynerleriyle çalışacak şekilde tasarlanmıştır.

**Durum** — Tek operatörlü pilot. Yalnızca güvenilen arşivlerle, kontrollü bir test ortamında kullanın. Proje paketinde gerçek yapılandırma ve yedekler bulunmamalıdır.

## İlk çalıştırma

Docker Compose ve Linux konteyner desteği gerekir. Önce yalnızca katalog ekranını çalıştırabilirsiniz. Hedef sunucu veya Databasus anahtarı bu aşamada gerekmez.

1. Depo dışında üç ayrı konum hazırlayın. Yapılandırma dosyası, salt okunur yedek dizini ve özel dosyalar dizini birbirinden ayrı olmalıdır. Yedek dizini olarak kaynak kod klasörünü seçmeyin.
2. [.env.example](.env.example) şablonunu depo dışında `kasapg.env` adıyla saklayın. `SECRETS_DIR` yalnızca KasaPG’ye ayrılmış özel dizini göstermelidir. Bu dizindeki `app_password` dosyasına parola yöneticisiyle üretilmiş en az 16 karakterlik benzersiz bir parola koyun. Dosyaları yalnızca işletmeci ve konteynerdeki uygulama kullanıcısı okuyabilmelidir. Diğer kullanıcılara okuma izni açmayın.
3. Aşağıdaki kaynak türlerinden birini seçin. Komutları proje kökünden çalıştırın. Örnek yollardaki `/example` bölümünü kendi dış yapılandırma konumunuzla değiştirin. Windows üzerinde mutlak yolları ileri eğik çizgiyle yazabilirsiniz.
4. [Yerel paneli açın](http://127.0.0.1:8080) ve uygulama parolasıyla giriş yapın. Başka makineden erişim için kurumunuzun doğrulanmış TLS geçidini veya SSH tünelini kullanın. HTTPS geçidinde `COOKIE_SECURE=true` seçin. Paneli doğrudan internete açmayın.

## Profillerle çalışma

**Profiller → Hedefler → Hedef veritabanı ekle** ekranından sunucu, port, kullanıcı, parola, veritabanı ve TLS tercihini bir kez kaydedin. Aynı sunucudaki farklı veritabanları için ayrı profil oluşturun. “Bağlantıyı test et” işlemi seçilen veritabanına bağlanır ve oluşturma yetkiniz bulunan şemaları önerir. İsterseniz varsayılan hedef şemayı belirtin. Uzak bağlantılarda sunucu adı doğrulamasını kullanın. Özel sertifika otoritesi için `TARGET_CA_FILE` tanımlayın.

1. **Depolama alanları** sekmesinde yerel kökü, alt dizinini veya SFTP sunucusunu kaydedin. Yerel kök için dizin alanı boş kalabilir. Birden fazla depolama alanı tanımlanabilir. Uzak bağlantılar kurulumun SSH anahtarını ve doğrulanmış sunucu anahtarları dosyasını kullanır.
2. **Kaynaklar** sekmesinde depolama alanı ve taramada bulunan yedek grubunu seçin. Grup, Databasus dosya adından tarih ve kimlik çıkarılarak elde edilen etikettir. Sıradan bir dump için listede görünen tam etiketi kullanın. Eşleme büyük/küçük harfe duyarlıdır. Varsayılan hedef seçin veya kararı her aktarıma bırakın.
3. **Yedekler** ekranında kaynağa göre filtreleyin. Eşlenmemiş dosyalar tüm kaynaklar listesinde kalır. Bir tablo veya şema seçip geri yükleme planını açın. Kayıtlı varsayılanlar forma gelir. Bunları o işlem için değiştirebilir veya **Hedef veritabanı ekle** ile seçimden ayrılmadan yeni hedef oluşturabilirsiniz.
4. **Düzenle** ile adı, varsayılan şemayı veya etkinlik durumunu değiştirebilirsiniz. Boş parola mevcut değeri korur. Sunucu, port, kullanıcı, veritabanı veya TLS değişirse parola yeniden istenir. Kayıtlı parola arayüze dönmez. Bir kaynakta kullanılan depolama veya hedefi silmeden önce bağlantısını kaldırın. Profil değişiklikleri bekleyen onayları geçersiz kılar.

### Profil verisinin saklanması

Profil alanları ve parolalar AES-256-GCM ile şifrelenir. Varsayılan kurulumda şifreli kayıtlar `scratch`, rastgele anahtar ayrı `profile_keys` Docker biriminde kalır. İkisini ayrı ve erişim denetimli biçimde yedekleyin. Birimleri silmek veya anahtarı kaybetmek profilleri kullanılamaz hale getirebilir. Uygulamayı ilk başlatmadan önce `PROFILE_KEY_FILE` ile tam 32 rastgele bayttan oluşan harici anahtar sağlanabilir. Bu anahtar Databasus anahtarından bağımsızdır.

Kayıtları ayrı bir uygulama PostgreSQL veritabanında saklamak için `PROFILE_DB_FILE` içinde tek satırlık libpq bağlantı tanımı sağlayın. KasaPG `kasapg_profiles` tablosunu oluşturur ve şifreli içeriği burada saklar. Uygulama veritabanı için ayrı bir rol kullanın. Depolama yöntemini değiştirmek mevcut kayıtları otomatik taşımaz. İlk kurulumda yöntemi seçin. Tek yazıcı ve tek uygulama süreci kullanın.

### Aynı sunucu veya yerel yedek klasörü

`BACKUP_SOURCE=local` ve `BACKUP_DIR` için makinedeki mutlak yedek yolunu tanımlayın. Yerel ek Compose dosyası dizini salt okunur olarak bağlar. Dizin bulunamazsa başlatma başarısız olur.

```sh
docker compose --env-file /example/config/kasapg.env -f compose.yaml -f compose.local.yaml up -d --build
```

### Farklı sunucu veya geliştirici bilgisayarından SFTP

`BACKUP_SOURCE=sftp` seçin ve `BACKUP_DIR` değerini başlangıçta boş bırakın. Sunucu, port, kullanıcı ve mutlak uzak dizini **Profiller → Depolama alanları** ekranına girin. Salt okunur ve dizinle sınırlandırılmış bir hesap kullanın. Özel dizindeki `source_key` ve `known_hosts` dosyalarını hazırlayın. Sunucu parmak izini güvenilir bir kanaldan doğrulayın. Şablondaki `SSH_KEY_FILE` ile `SSH_KNOWN_HOSTS` satırlarını etkinleştirin. Yalnız SFTP kullanıyorsanız yerel ek dosyayı kullanmayın.

Eski kurulumlarda kayıtlı depolama yokken dış yapılandırmadaki kaynak taranır. İlk depolama profilinden itibaren sadece kayıtlı etkin alanlar taranır. Son alan silinirse yapılandırılmış eski kaynak yeniden görünür. Aynı anda yerel ve SFTP kullanmak için yerel ek dosyayla başlatıp her iki alanı da panelde ekleyin.

```sh
docker compose --env-file /example/config/kasapg.env -f compose.yaml up -d --build
```

Her iki kurulumda da aynı seçeneklerle `up -d --build` yerine `down` kullanarak servisleri durdurabilirsiniz. Bu komut harici yedekleri silmez.

## Katalog ve şifreleme

- Tarama başlangıçta ve `SCAN_INTERVAL_SECONDS` aralığında çalışır. Alt klasörler `BACKUP_RECURSIVE` ile yönetilir. `FILE_STABLE_SECONDS`, yeni yazılmış dosyalar için asgari bekleme süresidir. Tek başına bütünlük garantisi vermez.
- Uzantısız dosya ve aynı adın sonuna eklenen `.metadata` tek kayıt olur. Tek başına kalan metadata ve desteklenmeyen biçimler nedenleriyle gösterilir. Dosya zamanları tarayıcı saat diliminde, arşiv başlığı araçtan geldiği biçimde gösterilir.
- Şifreli yedekler anahtar olmadan listelenebilir. İçeriği açmak için kurulumun yetkili Databasus anahtarını yalnızca uygulamanın özel dizininde `databasus_key` olarak sağlayın. Şablondaki `DATABASUS_KEY_FILE` satırını etkinleştirin. Anahtarı koda, tarayıcıya veya sohbete girmeyin. Bu anahtarı ayrı bir makineye aktarmak istemiyorsanız uygulamayı kaynak makinede çalıştırıp panele güvenli bağlantıyla erişin.
- SFTP’de seçimden önce yalnızca dosya bilgileri, imza ve metadata okunur. “İçeriği aç” seçilen dosyayı geçici alana aktarır. Prova için dosya tekrar okunur. Aynı anda kaynak kopyası, aktarım paketi, SQL çıktısı ve ayrı hazırlık veritabanları için yeterli disk gerekir.
- [Databasus kurtarma kılavuzu](https://databasus.com/how-to-recover-without-databasus/) ve [PostgreSQL arşiv aracı](https://www.postgresql.org/docs/16/app-pgrestore.html) biçim ve güven varsayımlarını açıklar.

## Geri yüklemeyi etkinleştirme

Özel dizinde hazırlık sunucusunun bağlantı dosyasını oluşturun. Şablondaki `STAGE_DSN_FILE` satırını etkinleştirip uygulamayı yeniden oluşturun. Hedef eklemek ve bağlantıyı test etmek için hazırlık sunucusu gerekmez. Prova ve aktarım için gereklidir.

- `stage` tek satırlık libpq bağlantı tanımı içerir. Yalıtılmış PostgreSQL 16 hazırlık sunucusu geçici veritabanları oluşturup kaldırabilmelidir. Mekânsal arşivler için PostGIS kurulumu ve geçici veritabanında etkinleştirme yetkisi gerekir. Bu sunucunun dış ağ ve hedef sistem erişimini kapatın.
- `TARGETS_FILE` eski kurulumlar için isteğe bağlıdır. `targets.json` içindeki profiller geri yükleme formunda salt okunur seçeneklerdir. Yeni hedefleri panelden ekleyin. Hedef süper kullanıcı olamaz. Hedef rolüne yalnızca gerekli oluşturma yetkilerini verin. Hedefi hazırlık sunucusundan ayırın. Örnekler gerçek bağlantı veya parola içermez.

```text
host=stage.example.invalid dbname=demo user=builder sslmode=verify-full sslrootcert=/run/private/ca.crt
```

```json
{
  "Deneme / demo": "host=target.example.invalid dbname=demo user=writer sslmode=verify-full sslrootcert=/run/private/ca.crt"
}
```

**Operatör akışı** — Yedeği seçin, şema satırına veya içindeki tabloya tıklayın, “Geri yüklemeyi planla” düğmesini kullanın. Hedef profili, şema, gerekirse tablo adı ve yapı seçeneğini belirleyin. Prova sonucundaki hedefi ve satır sayılarını kontrol edin. Onay 15 dakika geçerlidir ve tek kullanımlıktır. Mevcut tabloya yazılmaz. Sonuç belirsizse aynı işlemi yinelemeden hedefteki durumu inceleyin.

## Pilot sınırları

- PostgreSQL 16 CUSTOM arşivinden PostgreSQL 16 hedefine, bir şema veya bir tablo. Tam şema için yeni ad gerekir. Yalnızca yapı ve yapı ile veri seçenekleri vardır.
- Seçilen şemanın tanımları geçici veritabanında hazırlanır. Başka şemalara bağlı tanımlar, fonksiyonlar, desteklenmeyen adlar, RLS, bölümleme, büyük nesneler ve karmaşık bağımlılıklar işi engelleyebilir. Filtrelenen liste bağımlılıkların eksiksiz taşınacağını garanti etmez. PostGIS arşivlerinde hedefte de PostGIS aranır.
- Tek etkin oturum ve tek arka plan işi vardır. Kalıcı iş kuyruğu, iş iptali, çok kullanıcılı roller, ikinci onay, uzun süreli denetim ve otomatik kesinti kurtarması henüz yoktur. Tarayıcının kapatılması çalışan işi durdurmaz. Yeniden başlatmada bekleyen planlar geçersiz olur.
- Çalışma alanı ayrı bir Docker birimidir. Açılmış yedek ve SQL dosyaları geçici olarak burada bulunabilir. Şifreli disk kullanın. Normal akışta dosyalar temizlenir. Ani kapanma sonrasında çalışma alanını ve hazırlık sunucusunu yetkili yönetici kontrol etmelidir. İş geçmişi yalnızca işlem türü, zaman ve sonucu saklar.
- KasaPG bir arşiv güvenlik tarayıcısı değildir. Kaynağı doğrulanmamış yedekleri çalıştırmayın. Üretime açmadan önce [proje planındaki](PROJE_PLANI.md) işletim ve güvenlik kabul ölçütlerini tamamlayın.

[Geliştirme rehberi](docs/GELISTIRME.md) · [Mimari](docs/MIMARI.md) · [Karar kayıtları](docs/KARARLAR.md) · [AI ajan rehberi](AGENTS.md)
