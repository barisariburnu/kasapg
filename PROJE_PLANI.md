# KasaPG

**Databasus yedeklerinden seçmeli PostgreSQL geri yükleme paneli**

Proje planı · Pilot ve sonraki sürümler

KasaPG, Databasus’un oluşturduğu PostgreSQL yedeklerini salt okunur tarayan, içeriklerini şema ve tablo düzeyinde gösteren bir web uygulamasıdır. Operatör bir yedek seçer, kurtarmak istediği nesneyi bulur ve hedef sunucuyu, veritabanını, şemayı ve gerekiyorsa yeni tablo adını belirler. Uygulama bağımlılıkları ve çakışmaları gösterir, onaylanan aktarımı çalıştırır ve sonucu doğrular.

**Başarı ölçütü** — Bir operatör, dün silinen bir tablonun yedekteki hâlini ayrı bir adla açabilmeli. Bunun için kaynak sunucuya erişmesi, tüm veritabanının verilerini geri yüklemesi veya çalışan tabloyu değiştirmesi gerekmemeli. Yedek oluşturma, zamanlama ve saklama işlemleri Databasus’ta kalır.

## 1. Kurulum ve erişim modeli

KasaPG aynı kod ve arayüzle üç durumda çalışır.

| Uygulamanın konumu | Kaynağa erişim | Yapılandırma |
|---|---|---|
| Yedeklerin bulunduğu sunucu | Salt okunur dizin | `BACKUP_SOURCE=local` |
| Ayrı uygulama sunucusu | SSH üzerinden SFTP | `BACKUP_SOURCE=sftp`, doğrulanmış sunucu anahtarı ve salt okunur hesap |
| Geliştirici bilgisayarı | Yerel örnekler veya SFTP | Yerel dosya yolu veya uzak dizin, Docker Compose ya da yerel Python ortamı |

Web tarayıcısı sadece KasaPG ile konuşur. SSH bağlantısını uygulama açar. Kaynak dosya sunucusu, geçici PostgreSQL sunucusu ve hedef veritabanı birbirinden bağımsız yapılandırılır. Üretim verilerine ait hiçbir tanım, ölçüm, adres, kullanıcı adı veya dosya bu belgeye eklenmez. Tüm örnekler sentetiktir.

**İki yedek türü** — Okunabilir PostgreSQL CUSTOM arşivi veya Databasus’un şifreli dosya ve metadata çifti. Şifreli dosya için anahtarsız katalog taraması yapılabilir. Nesne listesi ve geri yükleme için anahtar dosyası gerekir. Teknik ayrıntılar [Databasus kurtarma rehberinde](https://databasus.com/how-to-recover-without-databasus/) açıklanır. Bu belge hedef özellikleri tanımlar. Güncel uygulama sınırları [README](README.md) içinde izlenir.

## 2. Kullanıcı akışı

Operatör önce depolama alanını tanımlar. Depolamada bulunan her yedek grubunu bir kaynak profiliyle eşleyebilir. Hedef veritabanlarını tek sefer kaydeder, bağlantıyı sınar ve isteğe bağlı bir hedef şema belirler. Kaynak profiline bağlı varsayılan hedef, geri yükleme formunda otomatik seçilir. Operatör onaydan önce başka hedef seçebilir veya formdan ayrılmadan yeni bir hedef ekleyebilir. Mevcut kayıtlara bağlı profiller silinemez.

Örneklerde temsili nesne adları kullanılmıştır.

| Senaryo | Yedekteki nesne | Operatörün seçtiği hedef | Beklenen sonuç |
|---|---|---|---|
| Eski veriyi karşılaştırma | `demo.ornek` | Test sunucusu → `inceleme` → `kurtarma.ornek_kopya` | Yeni tablo oluşur. Mevcut `demo.ornek` korunur. |
| Silinen tabloyu kurtarma | `demo.ornek` | Yetkili sunucu → `deneme` → `demo.ornek` | Hedef tablo yoksa ve bağımlılıklar uygunsa aynı adla oluşturulur. |
| Şemayı farklı adla açma | `demo` | Test sunucusu → `inceleme` → `demo_kopya` | Desteklenen şema nesneleri aynı tablo adlarıyla yeni şemaya taşınır. |
| Canlı tabloya denk gelme | `demo.ornek` | `deneme` → mevcut `demo.ornek` | İş engellenir. Operatör yeni ad veya farklı hedef seçer. |

### Ekranlar

1. **Yedekler.** En yeni yedekler üstte listelenir. Operatör tarih aralığı, kaynak veritabanı, biçim ve durumla filtreler. “Yeniden tara” işlemi arka planda çalışır. Dosyaya erişilemiyorsa nedeni aynı satırda görünür.
2. **Yedek içeriği.** Solda şema ağacı, sağda aranabilir tablo listesi bulunur. “Yapı var”, “Veri girdisi var” ve “Eklenti verisi” ayrı işaretlerdir. Aynı adlı tablolar tam şema adıyla gösterilir. Görünüm, fonksiyon ve tetikleyiciler ilgili nesnenin ayrıntılarında listelenir.
3. **Hedef seçimi.** Operatör yetkili bağlantı profilini, mevcut veritabanını, mevcut veya yeni şemayı seçer. Tek tablo seçtiyse hedef tablo adını düzenleyebilir. Tüm şema seçtiyse yalnızca hedef şema adı değişir. Arayüz kaynak ve hedefi yan yana gösterir.
4. **Ön kontrol ve prova.** Sistem oluşturulacak, önceden bulunması gereken ve aktarım dışında kalan nesneleri ayrı listeler. Örneğin “Hedefte PostGIS etkin değil. Geometri sütunu oluşturulamaz.” uyarısı işi engeller. Hedefe yazmadan yapılan prova, geçici ortamda gerçek aktarımı sınar.
5. **Onay ve izleme.** Operatör sunucu, veritabanı, tam nesne adları, veri kapsamı ve uyarıları görür. Onaydan sonra işi takip eder, uygun aşamada iptal edebilir ve tarayıcı kapansa da geçmişten sonucu açabilir.
6. **İş raporu.** Kim, hangi yedekten, nereye, ne zaman aktarım yaptı? Kaç satır aktarıldı? Hangi nesneler doğrulandı? Hata olursa hangi aşamada durdu ve hedef değişti mi? Rapor bu soruları yanıtlar.

## 3. İlk sürümün sınırları

| Konu | İlk sürüm | Sonraki sürüm adayı |
|---|---|---|
| Kaynak | Yerel dizin ve SFTP üzerinden PostgreSQL CUSTOM ile şifreli Databasus çiftleri | Ek arşiv biçimleri, nesne depoları ve Databasus entegrasyonu |
| Seçim | İş başına bir tablo veya bir şema, yapı ve veri birlikte ya da yalnızca yapı | Çoklu tablo seçimi, satır filtresi |
| Hedef | Kayıtlı sunucuda mevcut veritabanı, yeni şema veya mevcut şemada yeni tablo | Yetkili yeni veritabanı oluşturma, mevcut şemaları birleştirme |
| Çakışma | Durdur ve yeni ad öner. Aynı adlı indeks ve sequence de kontrol edilir. | Mevcut tabloya yalnızca veri aktarımı, anahtar bazlı birleştirme ve kontrollü değiştirme |
| Uyumluluk | İlk pilot PostgreSQL 16 → 16, zstd ve doğrulanmış PostGIS tipleri | Test matrisi genişledikçe diğer kaynak ve hedef sürümleri |

Şifreli dosyalar yalnızca seçildiklerinde geçici çalışma alanında açılır. Şifreli olduğu doğrulanamayan dosyaya “Biçim tanınmadı” denir. Fiziksel yedek, WAL/PITR zinciri ve düz SQL dosyaları katalogda durumlarıyla görünür. Bunlardan doğrudan tablo seçilmez. [Databasus güvenlik ve şifreleme açıklaması](https://databasus.com/security/).

## 4. Dizin ve metadata tasarımı

Önerilen Docker Compose kurulumunda kullanıcının değiştireceği ana ayar `BACKUP_DIR` olur. Aşağıdaki örnek planlanan yapılandırmayı gösterir.

```dotenv
BACKUP_SOURCE=local
BACKUP_DIR=/example/archives
BACKUP_RECURSIVE=true
SCAN_INTERVAL_SECONDS=300
FILE_STABLE_SECONDS=60
DISPLAY_TIMEZONE=UTC
MAX_CONCURRENT_RESTORES=1
WORK_DIR=/example/scratch
```

Uzak erişimde BACKUP_DIR uzak dosya sistemindeki dizindir. Yerel modda Compose, ana makinedeki `${BACKUP_DIR}` dizinini yalnızca tarama ve hazırlama görevlerine `/backups:ro` olarak bağlar. Çalışma dizini ayrı, yazılabilir ve erişimi kısıtlıdır. Kaynak dizini yoksa uygulama boş bir dizin oluşturmaz, yapılandırma hatası verir. Gerçek yedekler, geçici aktarımlar ve gizli bilgiler kod deposunun dışında tutulur.

| Bilgi kaynağı | Ekranda gösterilecek alanlar |
|---|---|
| Dosya sistemi | Dosya adı, göreli yol, bayt boyutu, son değişiklik, son görülme zamanı, okunabilirlik |
| Arşiv başlığı | Kaynak veritabanı, arşiv zamanı ve saat dilimi bilgisi, PostgreSQL ve pg_dump sürümleri, biçim, sıkıştırma, katalog sürümü |
| İçindekiler listesi (TOC) | Girdi kimliği, nesne türü, şema, ad, varsa sahip, yapı ve veri durumu, eklentiler ve nesne sayıları |
| Uygulama | Son tarama, parmak izi, hata nedeni, son prova, geri yükleme geçmişi ve doğrulama sonucu |

Kesin satır sayısı ve açılmış tablo boyutu katalogdan tahmin edilmez. Bunlar veri hazırlandıktan sonra ölçülür. Databasus görev kimliği, çalışma süresi ve başarı durumu dosyadan güvenle alınamıyorsa “Bilinmiyor” gösterilir. Saat dilimi bulunmayan arşiv zamanına kendiliğinden UTC atanmaz.

**Tarama kuralları**

- Başlangıçta, belirlenen aralıkta ve kullanıcı isteğiyle tara. Uzantıya bakılmaksızın normal dosyaları keşfet. Başlık ve araç çıktısıyla biçimi belirle. Sembolik bağlantıları ve dizin dışına yönlendiren bağlantıları izleme.
- Boyutu veya değişiklik zamanı değişen dosyayı “Yazılıyor olabilir” olarak göster. En az iki gözlem ve bekleme süresi sonrasında kataloğu oku. Sabit dosya boyutu tek başına tamamlanma kanıtı sayılmaz.
- Her dosya için “Katalog hazır”, “Okunamadı”, “Desteklenmiyor” veya “Artık mevcut değil” durumunu tut. Tek dosyanın hatası diğer yedekleri gizlemesin. Silinen dosyanın iş geçmişini koru.
- Değişmeyen katalogları yeniden kullan. Seçilen yedeğin değişmez kopyasını veya depolama anlık görüntüsünü hazırla, SHA-256 özetini plana bağla. Okuma sırasında değişen kaynağı reddet. Onaydan sonra başka bir dosyaya sessizce geçme.

## 5. Geri yükleme motoru

**Temel teknik karar** — PostgreSQL’in [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html) aracı arşivi listeler ve seçili girdileri yükler. `-t` ve `-n` filtreleri tüm bağımlılıkları kendiliğinden getirmez. Örneğin tablo seçimi indeksleri dışarıda bırakabilir. Araçta kaynak adını başka bir hedef adına eşleyen genel bir seçenek de bulunmaz. Bu nedenle ilk sürümde isim değişiklikleri yalıtılmış bir hazırlık veritabanında yapılır.

### İşlem sırası

1. **Seçimi sabitle.** Arşiv kimliğini, TOC kimliklerini, kapsamı ve hedef profilini doğrula. Dosya yolunu veya komut satırını tarayıcıdan alma. Boşluk ve özel karakter içeren adlar belirsizse işlemden önce kesin kimlik eşlemesi iste.
2. **Hedefi salt okunur incele.** Sunucu kimliği, veritabanı, yazılabilirlik, sürüm, karakter kodlaması, yetki, eklentiler ve isim çakışmalarını kontrol et. Kaynak şemaya erişim gerekmez. Geçici disk, hedef kapasitesi ve işlem günlüğü için alan hesabı yap. Ölçülemeyen hedef kapasitesini raporla.
3. **Bağımlılıkları çıkar.** İşe özel, izole PostgreSQL ortamında gerektiğinde arşivin tüm nesne tanımlarını verisiz kur. Katalogları ve `pg_depend` ilişkilerini kullanarak tablo, tip, varsayılan değer, sequence, kısıt, indeks, görünüm ve tetikleyici ilişkilerini belirle. Bu aşamada diğer tabloların satırlarını yükleme.
4. **Seçilen veriyi hazırla.** Temiz bir hazırlık veritabanında gereken tanımları, seçili `TABLE DATA` ve ilişkili `SEQUENCE SET` girdilerini, ardından indeks ve kısıtları arşiv sırasına göre uygula. `pg_restore --use-list` listesi sunucuda üretilir. Yapı modunda veri ve kaydedilmiş sayaç durumları atlanır. Hatalarda işi durdur.
5. **İsimleri eşle.** Hazırlık ortamında [ALTER SCHEMA … RENAME TO](https://www.postgresql.org/docs/16/sql-alterschema.html) veya [ALTER TABLE … SET SCHEMA ve RENAME TO](https://www.postgresql.org/docs/16/sql-altertable.html) kullan. Bağlı indeks ve sequence adlarını ayrıca kontrol et. SQL metninde toplu bul/değiştir yapma. Aynı şemaya ikinci kopya alınırken desteklenen bağlı nesnelere benzersiz ad üret ve operatöre göster.
6. **Aktarım paketini doğrula.** [pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html) ile eşlenmiş nesneleri yeniden dışa aktar. Yeni arşivin içeriğini onay kapsamıyla karşılaştır. Hedefin ilgili ön koşullarını taklit eden boş bir prova ortamında aynı paketi yükle. Plan dışı nesne, çözülmemiş bağımlılık veya satır farkı varsa ilerleme.
7. **Onay al.** Kaynak özeti, paket özeti, hedef kimliği, isimler, kapsam, beklenen satırlar ve uyarılar tek bir plan sürümüne bağlanır. Hedef veya seçim değişirse eski onay geçersiz olur. Hazırlanan paket süreli saklanır.
8. **Hedefe uygula.** Yalnızca doğrulanan paketi kullan. Hedefte kilit al, ön koşulları yeniden kontrol et, yeni nesneleri ve veriyi tek bir işlemde oluştur. Kaynak sahiplikleri, erişim izinleri ve tablespace eşlemeleri aktarılmaz. `--clean`, `--create`, `DROP`, `TRUNCATE` ve mevcut sayaçlara yazma kapalıdır.
9. **Doğrula ve kapat.** İşlem tamamlanmadan önce satır sayılarını, sütun türlerini, anahtarları, indeks geçerliliğini ve yeni sayaç durumunu hazırlık raporuyla karşılaştır. Beklenen sonuçtan sapma hata üretir. Başarıda onayla, hatada geri al. Sonucu kaydet ve işe ait geçici verileri temizle.

Hedefte kilit, yükleme ve doğrulamanın aynı oturumda kalması için teknik denemede [psql](https://www.postgresql.org/docs/16/app-psql.html) ile `-X --single-transaction -v ON_ERROR_STOP=1` ve sıralı dosyalar sınanır. Yalnızca güvenilen, yeniden üretilmiş ve kapsamı kontrol edilmiş paketler kabul edilir. Kendi işlem yönetimini içeren veya tek işlemde çalışmayan komutlar reddedilir. Tek işlem sınırlarını aşan işler için ilk sürümde kısmi yazıma geçilmez.

### Bağımlılık kararları

| Durum | Uygulamanın davranışı |
|---|---|
| Tabloya ait PK, UNIQUE, CHECK, indeks, identity veya sahipli sequence | İlgili tanımları ve uygun sayaç durumunu dahil et. Eksik öğeyi sessizce atlama. |
| Başka tabloya giden yabancı anahtar | Aynı kapsamdaysa doğru sırada yükle. Dışarıdaysa hedefteki karşılığı ve veri uyumu kanıtlanamıyorsa dur. Başka tablonun verisini izinsiz taşıma. |
| Geometri veya coğrafya sütunu | Gereken PostGIS bileşenlerini, tip, boyut ve SRID uyumunu kontrol et. Özel koordinat sistemi eksikse belirt. Eklentileri DBA hazırlar. |
| Görünüm, fonksiyon veya tetikleyici | Şema kapsamındaki desteklenen nesneleri doğrula. Dinamik SQL, sabit şema adı veya belirsiz dış referans varsa otomatik yeniden adlandırmayı engelle. |
| Bölümlü tablo, paylaşılan sequence, large object, yabancı tablo, RLS veya özel yetki gereksinimi | Ayrı kabul testi geçene kadar gerekçesiyle engelle. Şemanın bir kısmını atlayıp tamamını başarılı gösterme. |

PostgreSQL, metin olarak tanımlanmış [fonksiyon gövdelerindeki bütün bağımlılıkları izleyemez](https://www.postgresql.org/docs/16/ddl-depend.html). Başarılı bir prova da her dinamik sorgunun doğru çalışacağını kanıtlamaz. Operatör, desteklenmeyen nesnenin adını ve çözüm önerisini görmelidir.

## 6. Uygulama mimarisi

İlk kurulum için tek sunucuda Docker Compose, Türkçe web arayüzü ve aynı anda bir geri yükleme işi önerilir. Bu seçim ilk pilotun işletim yükünü ve disk rekabetini azaltır. Aşağıdaki teknoloji tercihleri değiştirilebilir.

| Bileşen | Öneri ve sorumluluk |
|---|---|
| Web ve API | Python, FastAPI, HTML, CSS ve yalın JavaScript. Oturum, roller, arama, seçim, ön kontrol ve onay. |
| Uygulama veritabanı | Ayrı PostgreSQL veritabanı. Katalog, iş kuyruğu, plan sürümleri ve denetim kayıtları. Yedek satırlarını tutmaz. |
| Arka plan çalışanı | Kalıcı kuyruktan görev alır, PostgreSQL araçlarını argüman dizileriyle çağırır, süre ve kaynak tüketimini izler. |
| Hazırlık ortamı | İşe ayrılmış PostgreSQL 16 ve gereken [PostGIS bileşenleri](https://postgis.net/docs/postgis_installation.html). Üretim bağlantı bilgilerine ve dış ağa erişimi yoktur. |
| Hedefe aktarım | Ayrı yetkili süreç. Yalnızca onaylı paket ve seçilen hedefe erişir. Tarayıcı ve hazırlık veritabanı hedef parolasını alamaz. |

**Temel kayıtlar** — `backups` ve `archive_entries` dosya sürümünü ve içeriğini, `target_profiles` izinli sunucu ve gizli bilgi referansını, `restore_plans` onay kapsamını, `jobs` ve `job_events` yürütmeyi, `audit_events` kullanıcı işlemlerini tutar. Bir TOC kimliği ancak ilgili arşiv sürümüyle birlikte benzersizdir.

**API taslağı**

| İstek | Sonuç |
|---|---|
| `POST /scans`, `GET /backups` | Tarama başlatma ve sayfalı yedek listesi |
| `GET /backups/{id}/entries` | Filtrelenmiş şema ve nesne ağacı |
| `GET /targets`, `GET /targets/{id}/databases` | Rolün erişebildiği profiller ve veritabanları |
| `POST /restore-plans`, `GET /restore-plans/{id}` | Hazırlık, prova, engeller, eşleme ve rapor |
| `POST /restore-plans/{id}/approve` | Plan sürümüne bağlı tek kullanımlık onay ve iş kimliği |
| `GET /jobs/{id}`, `POST /jobs/{id}/cancel` | Durum, olaylar, doğrulama ve iptal isteği |

## 7. Güvenlik ve işletim

- **Erişim.** İzleyici yetkili olduğu kataloğu ve geçmişi görür. Operatör plan oluşturur ve izinli hedefte çalıştırır. Yönetici bağlantı profillerini ve rol kapsamlarını belirler. Üretim profilleri varsayılan olarak kapalıdır. Açıldığında ikinci bir yetkilinin onayı gerekir.
- **Yedek güveni.** Kısmi geri yükleme de kaynakta tanımlanmış kodu çalıştırabilir. Sadece doğrulanmış kaynaktan gelen arşivleri çalıştır. Salt okunur dizin ve dosya özeti tek başına güven kanıtı değildir. Hazırlık işlemlerini kaynak ve ağ sınırlarıyla çalıştır. Kullanıcıya serbest SQL veya kabuk komutu alanı verme.
- **Gizli bilgiler.** Hedefler izinli profil listesinden seçilir. TLS sertifikası doğrulanır. Parolalar gizli bilgi deposu veya sınırlı erişimli dosyayla sağlanır. Hedef rolü yalnızca gerekli yetkilere sahip olur. Ham hata çıktılarındaki satır değerleri, bağlantı dizeleri ve parolalar günlüklerden çıkarılır.
- **Çakışma ve kesinti.** Aynı onay iki kez çalışmaz. Hedef veritabanı düzeyinde kilit kullanılır. İptalde çalışan süreç durdurulur ve işlemin geri alındığı doğrulanır. Bağlantı tam onay anında kesilirse “Sonuç belirsiz” gösterilir, hedef kontrol edilmeden iş tekrar edilmez.
- **Temizlik.** Geçici kopyalar ve paketler erişimi sınırlı, şifreli alanda tutulur. Başarı, hata, süre aşımı ve yeniden başlatma sonrası temizlenir. Denetim kaydı ayrı saklanır. Onaylanmış işlemi geri çevirmek için otomatik nesne silme yapılmaz.
- **İzleme.** Kuyruk süresi, aşama süreleri, disk kullanımı, hata nedenleri ve son başarılı tarama izlenir. Ölçülemeyen aşamalarda yapay yüzde yerine aşama adı ve geçen süre gösterilir.

## 8. Teslim planı ve efor

Tahmin, tam zamanlı bir geliştirici ve gerektiğinde PostgreSQL yöneticisi desteği varsayar. Süreler kişi iş günüdür. İlk teknik denemeden sonra gerçek disk, aktarım ve bağımlılık ölçümlerine göre güncellenir.

| Aşama | İş günü | Teslim ve geçiş ölçütü |
|---|---:|---|
| 0 · Teknik deneme | 3–5 | Sentetik PostgreSQL 16 + PostGIS yedeğinden bir tablo ve bir şema yeni adlarla test hedefine yüklenir. Bağımlılıklar, satır sayıları, süre ve en yüksek disk kullanımı kaydedilir. |
| 1 · Katalog | 4–6 | Compose, oturum, roller, `.env` dizini, tarayıcı ve katalog ekranı çalışır. Sentetik katalog beklenen nesneleri içerir. |
| 2 · Hedef ve plan | 4–6 | Bağlantı profilleri, yetki denetimi, seçim ekranı, ad eşleme ve çakışma raporu hazırdır. Hedefe yazmadan plan üretilebilir. |
| 3 · Tablo aktarımı | 6–9 | Tek tablo, PostGIS sütunu, bağlı indeks ve sequence ile yeni ada taşınır. Prova, onay, iptal ve geri alma testleri geçer. |
| 4 · Şema aktarımı | 5–8 | Şema bütünlüğü, görünüm ve fonksiyon bağımlılıkları sınanır. Belirsiz referans veya eksik nesne işlemi durdurur. |
| 5 · Pilot ve teslim | 4–6 | Hata kurtarma, kaynak limitleri, denetim, kurulum kılavuzu ve kullanıcı kabul testleri tamamlanır. Yetkili test ortamında temsili büyük yedekle prova yapılır. |
| **Toplam** | **26–40** | **Yaklaşık 5–8 geliştirme haftası.** Altyapı beklemeleri ve sonraki sürüm adayları hariçtir. |

**İlk karar noktası** — Teknik denemede temsili geometri tablosu, aynı şemadaki ikinci kopya ve farklı adla şema aktarımı kanıtlanmadan tam arayüz geliştirmesine geçilmez. Tetikleyicilerin sabit nesne adlarına bağlı olması durumunda hangi işlemlerin destekleneceği örnek bazında kayda geçirilir.

## 9. Kullanıcı kabul testleri

| No | Deneme | Geçme koşulu |
|---|---|---|
| K01 | Dizin ve alt dizinlerde geçerli, yazılmakta olan, bozuk ve tanınmayan dosyalar | Tüm dosyalar ayrı durumlarla görünür. Yalnızca uygun olanlar seçilebilir. |
| K02 | Sentetik yedeğin tekrar taranması | Tanımlar, veri girdileri ve eklenti kayıtları ayrılır. Metadata ikinci yedek oluşturmaz. |
| K03 | Aynı adlı iki tablo, Türkçe karakterler, büyük harf ve boşluk | Seçilen nesne kesin olarak eşleşir. Diğer tabloya ait veri taşınmaz. |
| K04 | Farklı sunucu, veritabanı, şema ve tablo adı | Doğru hedefte yeni tablo oluşur. Sentetik kaynakla satır içeriği, tipler, anahtarlar, indeksler ve sonraki kimlik değeri eşleşir. |
| K05 | Şemayı yeni adla yükleme ve yalnızca yapı seçimi | Şema kapsamı eksiksizdir. Yapı modunda kullanıcı tabloları boştur ve eski sayaç değerleri yüklenmez. |
| K06 | PostGIS bulunan ve bulunmayan hedefler | Uyumlu hedefte geometri, SRID ve mekânsal indeks korunur. Eksik eklentide yazma başlamaz. |
| K07 | Dış bağımlılık, sabit şema referansı, mevcut tablo veya ad çakışması | Etkilenen nesne ve gerekçe gösterilir. Mevcut nesneler ve veriler değişmez. |
| K08 | Onay sonrası değişen paket, hedef veya süresi geçmiş plan | Eski onay reddedilir. Aynı isteğin yinelenmesi ikinci iş başlatmaz. |
| K09 | Disk dolması, hata, iptal veya bağlantı kesilmesi | Kesin geri alma ile belirsiz sonuç ayırt edilir. Kısmi başarı bildirilmez ve geçici alan temizlenir. |
| K10 | Yetkisiz kullanıcı, dizin dışına bağlantı ve gizli bilgi içeren hata | Erişim engellenir. Günlükte parola, SQL veri satırı veya erişim anahtarı bulunmaz. |
| K11 | Büyük yedek, yeniden tarama ve hizmetin yeniden başlatılması | Arşiv bütünüyle belleğe alınmaz. Değişmeyen katalog yeniden okunmaz. İş geçmişi korunur ve süre, bellek, disk ölçümleri raporlanır. |

**Pilotun tamamlanması** için bu testlerin tümü geçmeli, örnek bir iş raporu DBA tarafından incelenmeli ve operatör yalnızca kurulum kılavuzu ile web ekranlarını kullanarak bir tablo ve bir şema kurtarabilmelidir. Üretime açılış için hedef yetkileri, saklama süresi, kapasite sınırları ve kabul edilebilir kurtarma süresi pilot ölçümlerine göre ayrıca belirlenir.
