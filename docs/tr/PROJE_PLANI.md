# KasaPG

**Databasus yedeklerinden seçmeli PostgreSQL geri yükleme paneli**

Proje planı · Pilot ve sonraki sürümler

KasaPG, Databasus’un oluşturduğu PostgreSQL yedeklerini salt okunur tarayan, içeriklerini şema ve tablo düzeyinde gösteren bir web uygulamasıdır. Operatör bir yedek seçer, kurtarmak istediği nesneyi bulur ve hedef sunucuyu, veritabanını, şemayı ve gerekiyorsa yeni tablo adını belirler. Uygulama sütun türlerini ve çakışmaları denetler, onaylanan aktarımı çalıştırır ve sonucu doğrular.

**Başarı ölçütü** — Bir operatör, dün silinen bir tablonun yedekteki hâlini ayrı bir adla açabilmeli. Bunun için kaynak sunucuya erişmesi, tüm veritabanının verilerini geri yüklemesi veya çalışan tabloyu değiştirmesi gerekmemeli. Yedek oluşturma, zamanlama ve saklama işlemleri Databasus’ta kalır.

## 1. Kurulum ve erişim modeli

KasaPG aynı kod ve arayüzle üç durumda çalışır.

| Uygulamanın konumu | Kaynağa erişim | Yapılandırma |
|---|---|---|
| Yedeklerin bulunduğu sunucu | Salt okunur dizin | Yerel depolama profili ve izinli yedek kökü |
| Ayrı uygulama sunucusu | SSH üzerinden SFTP | SFTP depolama profili, doğrulanmış sunucu anahtarı ve salt okunur hesap |
| Geliştirici bilgisayarı | Yerel örnekler veya SFTP | Docker Compose ve panelden tanımlanan depolama profilleri |

Web tarayıcısı sadece KasaPG ile konuşur. SSH bağlantısını uygulama açar. Kaynak dosya sunucusu, geçici PostgreSQL sunucusu ve hedef veritabanı birbirinden bağımsız yapılandırılır. Üretim verilerine ait hiçbir tanım, ölçüm, adres, kullanıcı adı veya dosya bu belgeye eklenmez. Tüm örnekler sentetiktir.

**İki yedek türü** — Okunabilir PostgreSQL CUSTOM arşivi veya Databasus’un şifreli dosya ve metadata çifti. Şifreli dosya için anahtarsız katalog taraması yapılabilir. Nesne listesi ve geri yükleme için anahtar dosyası gerekir. Teknik ayrıntılar [Databasus kurtarma rehberinde](https://databasus.com/how-to-recover-without-databasus/) açıklanır. Bu belge hedef özellikleri tanımlar. Güncel uygulama sınırları [README](README.md) içinde izlenir.

## 2. Kullanıcı akışı

Operatör Yedek kaynakları ekranında bir klasör tanımlar. Aynı satırdaki Veritabanı eşle işlemiyle her yedek grubuna görünen ad ve varsayılan hedef atayabilir. Hedef veritabanlarını tek sefer kaydeder, bağlantıyı sınar ve isteğe bağlı bir hedef şema belirler. Kaynak profiline bağlı varsayılan hedef, geri yükleme formunda otomatik seçilir. Operatör onaydan önce başka hedef seçebilir veya formdan ayrılmadan yeni bir hedef ekleyebilir. Mevcut kayıtlara bağlı profiller silinemez.

Örneklerde temsili nesne adları kullanılmıştır.

| Senaryo | Yedekteki nesne | Operatörün seçtiği hedef | Beklenen sonuç |
|---|---|---|---|
| Eski veriyi karşılaştırma | `demo.ornek` | Test sunucusu → `inceleme` → `kurtarma.ornek_kopya` | Yeni tablo oluşur. Mevcut `demo.ornek` korunur. |
| Silinen tabloyu kurtarma | `demo.ornek` | Yetkili sunucu → `deneme` → `demo.ornek` | Hedef tablo yoksa ve bağımlılıklar uygunsa aynı adla oluşturulur. |
| Şemayı farklı adla açma | `demo` | Test sunucusu → `inceleme` → `demo_kopya` | Tablolar kendi adlarıyla hedef şemaya kopyalanır. |
| Canlı tabloya denk gelme | `demo.ornek` | `deneme` → mevcut `demo.ornek` | İş engellenir. Operatör yeni ad veya farklı hedef seçer. |

### Ekranlar

1. **Yedekler.** En yeni yedekler üstte listelenir. Operatör tarih aralığı, kaynak veritabanı, biçim ve durumla filtreler. “Yeniden tara” işlemi arka planda çalışır. Dosyaya erişilemiyorsa nedeni aynı satırda görünür.
2. **Yedek içeriği.** Şema ağacında tabloları ara ve aynı şemadan bir veya daha fazla tablo seç. Hangi tabloların satır verisi içerdiğini göster.
3. **Hedef seçimi.** Operatör yetkili bağlantı profilini, mevcut veritabanını, mevcut veya yeni şemayı seçer. Tek tablo seçtiyse hedef tablo adını düzenleyebilir. Birden fazla tabloda yalnızca hedef şema adı değişir. Arayüz kaynak ve hedefi yan yana gösterir.
4. **Ön kontrol ve prova.** Hedefe yazmadan satır sayılarını ve gereken sütun tiplerini doğrula.
5. **Onay ve izleme.** Operatör sunucu, veritabanı, tam nesne adları, veri kapsamı ve uyarıları görür. Onaydan sonra işi takip eder, uygun aşamada iptal edebilir ve tarayıcı kapansa da geçmişten sonucu açabilir.
6. **İş raporu.** Kim, hangi yedekten, nereye, ne zaman aktarım yaptı? Kaç satır aktarıldı? Hangi nesneler doğrulandı? Hata olursa hangi aşamada durdu ve hedef değişti mi? Rapor bu soruları yanıtlar.

## 3. İlk sürümün sınırları

| Konu | İlk sürüm | Sonraki sürüm adayı |
|---|---|---|
| Kaynak | Yerel dizin ve SFTP üzerinden PostgreSQL CUSTOM ile şifreli Databasus çiftleri | Ek arşiv biçimleri, nesne depoları ve Databasus entegrasyonu |
| Seçim | Aynı şemadan seçilen tabloların sütunları ve satırları | Birden fazla şemadan seçim, satır filtresi |
| Hedef | Kayıtlı sunucuda mevcut veritabanı, yeni şema veya mevcut şemada yeni tablo | Yetkili yeni veritabanı oluşturma, mevcut şemaları birleştirme |
| Çakışma | Durdur ve yeni ad öner. Mevcut tabloları değiştirme. | Ad eşleme önerileri |
| Uyumluluk | İlk pilot PostgreSQL 16 → 16, zstd ve doğrulanmış PostGIS tipleri | Test matrisi genişledikçe diğer kaynak ve hedef sürümleri |

Şifreli dosyalar yalnızca seçildiklerinde geçici çalışma alanında açılır. Şifreli olduğu doğrulanamayan dosyaya “Biçim tanınmadı” denir. Fiziksel yedek, WAL/PITR zinciri ve düz SQL dosyaları katalogda durumlarıyla görünür. Bunlardan doğrudan tablo seçilmez. [Databasus güvenlik ve şifreleme açıklaması](https://databasus.com/security/).

## 4. Dizin ve metadata tasarımı

Tek Compose dosyası web uygulamasını ve ağ erişimi kapalı hazırlık veritabanını başlatır. Operatör ilk açılışta yerel panelden parolasını oluşturur. Her depolama için erişim türü, dizin, alt dizin seçimi, tarama aralığı, dosya bekleme süresi ve kullanılacak anahtarlar panelden yönetilir. SFTP ve yerel kaynaklar aynı anda etkin olabilir.

Docker yalnızca izin verilen yedek kökünü ve özel dosya dizinini salt okunur bağlar. Yerel profiller bu kökün altına, uzak profiller doğrulanmış SFTP sunucusundaki mutlak dizine işaret eder. Çalışma alanı ve profil anahtarı ayrı birimlerde tutulur. Bağlama seçenekleri ve geçiş adımları [kurulum rehberindedir](README.md).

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

1. **Seçim.** Arşiv sürümünü ve seçilen tablo kimliklerini doğrula. Şema seçiminde yalnızca tablolara ait girdileri topla. Her tablonun veri girdisi bulunmalı.
2. **Hedef kontrolü.** Rolü, PostgreSQL sürümünü, şema oluşturma veya tablo ekleme yetkisini ve seçilen tüm adları kontrol et. Çakışma varsa yazmadan dur.
3. **Sütunlar.** Seçilen tablo tanımlarını PostgreSQL sözdizimi ağacına çevir. Yalnızca sütun adları ve veri tipleri ile yeni tablo tanımları oluştur. Eksiksiz değer üretilemeyen seçimleri reddet.
4. **Veri.** Ağdan yalıtılmış geçici ortamda yalnızca ilgili `TABLE DATA` girdilerini yükle. Tablo ve şema adlarını eşle. Yeni tabloları paketle.
5. **Prova.** Paketi ikinci bir geçici veritabanında yükle. Hedef eklentilerinin uyumunu ve tablo başına satır sayılarını sınayıp sonucu kullanıcıya göster.
6. **Onay ve aktarım.** Tek kullanımlık planı hedef, rol, paket özeti ve beklenen satır sayılarıyla doğrula. Yeni tabloları tek işlemde oluştur. Satır sayıları eşleşmezse işlemi geri al. Geçici dosyaları temizle.

### Aktarım kapsamı

| Kaynak | Hedefteki sonuç |
|---|---|
| Sütun adı, veri tipi, uzunluk, hassasiyet ve kayıtlı değer | Korunur. |
| Serial ve identity | Sayısal değer korunur. Otomatik üretim ve sayaç taşınmaz. |
| PK, FK, UNIQUE, CHECK, NOT NULL, varsayılan, indeks | Oluşturulmaz. |
| Tetikleyici, fonksiyon, görünüm, kural, sahiplik ve yetkiler | Kopyalanmaz. |
| PostGIS | Geometri ve SRID korunur. Gerekli eklenti hedefte önceden etkin olmalıdır. |
| Veri girdisi eksik tablo, hesaplanan sütun, kalıtım, bölümleme | Prova durur. Eksik kayıt üretilmez. |

## 6. Uygulama mimarisi

İlk kurulum için tek sunucuda Docker Compose, Türkçe web arayüzü ve aynı anda bir geri yükleme işi önerilir. Bu seçim ilk pilotun işletim yükünü ve disk rekabetini azaltır. Aşağıdaki teknoloji tercihleri değiştirilebilir.

| Bileşen | Öneri ve sorumluluk |
|---|---|
| Web ve API | FastAPI, React, TypeScript, shadcn ve Tailwind CSS. Oturum, roller, arama, seçim, ön kontrol ve onay. |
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
| 1 · Katalog | 4–6 | Compose, oturum, roller, depolama profilleri, tarayıcı ve katalog ekranı çalışır. Sentetik katalog beklenen nesneleri içerir. |
| 2 · Hedef ve plan | 4–6 | Bağlantı profilleri, yetki denetimi, seçim ekranı, ad eşleme ve çakışma raporu hazırdır. Hedefe yazmadan plan üretilebilir. |
| 3 · Tablo aktarımı | 6–9 | Tablo, veri tipleri ve satırlarıyla yeni ada taşınır. Yeni tabloda indeks veya sayaç bulunmaz. |
| 4 · Şema aktarımı | 5–8 | Seçilen tablolar birlikte doğrulanır. Tek bir çakışma tüm aktarımı durdurur. Şema içerisindeki diğer nesneler pakete girmez. |
| 5 · Pilot ve teslim | 4–6 | Hata kurtarma, kaynak limitleri, denetim, kurulum kılavuzu ve kullanıcı kabul testleri tamamlanır. Yetkili test ortamında temsili büyük yedekle prova yapılır. |
| **Toplam** | **26–40** | **Yaklaşık 5–8 geliştirme haftası.** Altyapı beklemeleri ve sonraki sürüm adayları hariçtir. |

**İlk karar noktası** — Temsili geometri tablosunu, aynı şemada ikinci kopyayı ve başka bir şemaya tablo adlarını koruyarak çoklu aktarımı doğrula.

## 9. Kullanıcı kabul testleri

| No | Deneme | Geçme koşulu |
|---|---|---|
| K01 | Dizin ve alt dizinlerde geçerli, yazılmakta olan, bozuk ve tanınmayan dosyalar | Tüm dosyalar ayrı durumlarla görünür. Yalnızca uygun olanlar seçilebilir. |
| K02 | Sentetik yedeğin tekrar taranması | Tanımlar, veri girdileri ve eklenti kayıtları ayrılır. Metadata ikinci yedek oluşturmaz. |
| K03 | Aynı adlı iki tablo, Türkçe karakterler, büyük harf ve boşluk | Seçilen nesne kesin olarak eşleşir. Diğer tabloya ait veri taşınmaz. |
| K04 | Farklı sunucu, veritabanı, şema ve tablo adı | Satır içeriği ve tipler eşleşir. Anahtar, kısıt, indeks ve yeni kimlik üreteci oluşmaz. |
| K05 | Şema seçimi | Yalnızca tablo sütunları ve satırları taşınır. Eksik veri girdisi aktarımı durdurur. |
| K06 | PostGIS bulunan ve bulunmayan hedefler | Gereken eklenti etkinse geometri ve SRID korunur. Mekânsal indeks oluşturulmaz. |
| K07 | Mevcut tabloyla ad çakışması | Aktarım başlamaz. Mevcut veriler korunur. |
| K08 | Onay sonrası değişen paket, hedef veya süresi geçmiş plan | Eski onay reddedilir. Aynı isteğin yinelenmesi ikinci iş başlatmaz. |
| K09 | Disk dolması, hata, iptal veya bağlantı kesilmesi | Kesin geri alma ile belirsiz sonuç ayırt edilir. Kısmi başarı bildirilmez ve geçici alan temizlenir. |
| K10 | Yetkisiz kullanıcı, dizin dışına bağlantı ve gizli bilgi içeren hata | Erişim engellenir. Günlükte parola, SQL veri satırı veya erişim anahtarı bulunmaz. |
| K11 | Büyük yedek, yeniden tarama ve hizmetin yeniden başlatılması | Arşiv bütünüyle belleğe alınmaz. Değişmeyen katalog yeniden okunmaz. İş geçmişi korunur ve süre, bellek, disk ölçümleri raporlanır. |

**Pilotun tamamlanması** için bu testlerin tümü geçmeli, örnek bir iş raporu DBA tarafından incelenmeli ve operatör yalnızca kurulum kılavuzu ile web ekranlarını kullanarak bir tablo ve bir şema kurtarabilmelidir. Üretime açılış için hedef yetkileri, saklama süresi, kapasite sınırları ve kabul edilebilir kurtarma süresi pilot ölçümlerine göre ayrıca belirlenir.
