# KasaPG mimarisi

## Kod haritası

| Modül | Sorumluluk | Sınır |
|---|---|---|
| `kasapg/source.py` | Yerel dizin, SFTP, eşleştirme, anlık kopya ve şifre çözme | Kaynakta dosya oluşturmaz. Özel metadata dışarı çıkmaz. |
| `kasapg/profiles.py` | Depolama, kaynak ve hedef profilleri, doğrulama, şifreli kayıt ve bağlantı testi | İstemciden serbest DSN almaz. Parolaları yalnızca sunucuda çözer. |
| `pg-query-python` | PostgreSQL sözdizimi ağacından yalnızca sütun adlarını ve tiplerini okur. | Kaynak tablo komutu doğrudan çalıştırılmaz. |
| `kasapg/postgres.py` | TOC okuma, ad denetimi, hazırlık, prova, hedef işlemi | Bağlantı bilgisini tarayıcıdan kabul etmez. |
| `kasapg/auth.py` | İlk kurulum ve scrypt doğrulaması | Parola özeti bir kez oluşturulur. Açık parola saklanmaz. |
| `kasapg/app.py` | Oturum, HTTP API, tarama zamanlaması, tek iş, onay ve geçmiş | Tek süreçte çalışır. Katalog ve onaylar bellektedir. |
| `frontend/src/` | React ve TypeScript ile giriş, katalog, profil, prova ve onay ekranları | React dinamik metni kaçışlar. API istemcisi göreli yollar kullanır. Yalnızca tema tercihi tarayıcıda kalıcıdır. |
| `frontend/src/components/ui/` | shadcn bileşenleri ve Radix etkileşimleri | Diyalogların kaydırma stili her HTML yanıtına özel CSP değeriyle yüklenir. |
| `kasapg/static/` | HTML şablonu ve simge | Docker derlemesi yerel JavaScript, CSS ve yazı tiplerini ekler. |
| `tests/` | Birim ve izole PostgreSQL testleri | Ortamdan gerçek bağlantı veya yedek alınmaz. |

## Veri akışı

1. `scan` her etkin depolama alanını kendi zaman aralığında, alt dizin ve bekleme ayarlarıyla tarar. Elle tarama tüm etkin alanları kapsar. Bir yedek ve yan dosyası tek kayıt olur. Dosya kimliği depolama kimliği ile göreli yolun özetidir. Kaynak profili, depolama ve yedek etiketi ikilisiyle eşleşir. Bir alanın hatası diğer alanların sonuçlarını silmez. Boyut, değiştirilme zamanı ve metadata özeti değişiklik kontrolünde kullanılır. Bunlar kaynak güvenilirliğinin kanıtı değildir.
2. `archive` seçilen yerel açık arşivi listelerken yerinde okur. Uzak veya şifreli arşivi sınırlı bir geçici alanda hazırlar. AES-GCM parça doğrulaması başarısız olursa çıktı kullanılmaz. Kaynak dosyayı yerinde değiştiren bir üretici yerine atomik yayımlama tercih edilmelidir.
3. `inspect` arşiv listesinden şema ve tablo kimliklerini, veri girdilerini ve tanım eşleşmelerini çıkarır. TOC metni belirsizse otomatik aktarım engellenir. Veri girdisinin varlığı satır sayısını kanıtlamaz.
4. `prepare` seçimi ve hedefi doğrular. PostgreSQL ayrıştırıcısıyla seçilen tablo tanımlarından yalnızca sütun adları ve tipleri alınır. Geçici veritabanında yeni tablolar oluşturulur. Yalnızca seçilen `TABLE DATA` kimlikleri yüklenir. İsimler eşlendikten sonra `pg_dump` ile bu tablolar paketlenir. Aynı paket ikinci bir geçici veritabanında denenir ve satır sayıları karşılaştırılır.
5. `apply` tek kullanımlık plan ve paket özetini kontrol eder. Hedefte nesneleri tek işlemde oluşturur ve işlem kapanmadan satır sayılarını karşılaştırır. Bağlantı kaybında kesin başarı veya geri alma varsayılmaz.
6. Geçici dizin iş bittiğinde veya plan süresi dolduğunda temizlenir. Yeni prova önceki planı geçersiz kılar. Kalıcı geçmişe seçilen nesneler, bağlantılar, paket özeti ve onay belirteci yazılmaz.

## HTTP sözleşmesi

| İstek | Sonuç |
|---|---|
| `POST /setup` | İlk yerel girişte benzersiz parolayı kaydeder ve oturum açar. |
| `GET /session`, `POST /login`, `POST /logout` | İlk kurulum ve oturum durumu, tek oturum açma veya kapatma |
| `GET /api`, `POST /api/scan` | Katalog özeti, hedef adları veya tarama işi |
| `POST /api/profiles` | Hedef bağlantısını doğrular. Başarılı kayıt bekleyen planları iptal eder. |
| `POST /api/profiles/test` | Hedef için `schemas`, `tls_supported` ve `superuser` veya depolama alanındaki gruplar |
| `POST /api/profiles/{id}/delete` | İlişkisiz kaydı siler. Yedeklere ve hedef nesnelere dokunmaz. |
| `GET /api/catalog/{id}`, `POST /api/catalog/{id}` | Bellekteki içerik veya okuma işi |
| `POST /api/plans` | `backup`, `schema_id`, `profile` ve hedef `schema` ile tablo verilerini prova eder. `table_ids` aynı şemadan benzersiz kimlikler içeren boş olmayan bir listedir. İsteğe bağlı `table_names` nesnesi seçili tablo kimliklerinin her birini benzersiz bir hedef adına eşler. Tek tablo için eski `table` alanı da desteklenir. Bu iki adlandırma yöntemi birlikte kullanılamaz. Eski istemcilerin `table_id` alanı liste ile birlikte kullanılamaz. Liste gönderilmez ve tekil kimlik boş bırakılırsa şema bütünüyle seçilir. Plan `names` ile kaynak adından hedef adına eşlemeyi, `rows` ile hedef adı başına satır sayısını bildirir. Eski aktarım seçenekleri reddedilir. |
| `POST /api/plans/{token}/approve` | Tek kullanımlık plan onayı profil, hedef, tablolar ve rolü kapsar. Ek onay alanı gerekmez. |
| `GET /api/jobs/{id}`, `GET /api/history` | Anlık iş durumu veya son 100 özet |

POST çağrıları uygulama başlığını ve en fazla 64 KB içerik uzunluğunu gerektirir. Özel SSH anahtarı yalnızca test ve kayıt isteğinde gönderilir. Yanıtta sadece kayıt durumu bulunur. Yüklenen anahtar bellekte ayrıştırılır. Bağlantı sırasında sunucu parmak izi doğrulanmadan kimlik doğrulamasına geçilmez. API çağrıları oturum çereziyle korunur. Erişim günlüklerinde URL ve çerez kaydı tutmayın. Ters proxy de onay belirtecini kaydetmemelidir.

## Hata sınırları

Katalog okunması prova anlamına gelmez. Prova başarısı da hedefe aktarım anlamına gelmez. Yeni bir nesne türü eklerken isim eşleme, bağımlılık, prova ve hedef doğrulamasını birlikte test edin. Yedekteki kod hazırlık sunucusunda çalışabilir. Hazırlık ortamına hedef parolaları veya dış ağ erişimi vermeyin.
