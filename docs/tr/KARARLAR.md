# KasaPG mimari kararları

## 001 · Kaynağı kurulum konumundan ayır

Aynı sunucuda yerel dosya erişimi, ayrı bir sunucuda veya geliştirici bilgisayarında SFTP kullanılır. Tüm dosya işlemleri aynı kaynak modülünden geçer. Uzak kabuk komutlarına bağlı olmayan bu tasarım, sadece SFTP yetkisi bulunan bir hesabı da destekler. Maliyeti, uzak içeriğin seçildiğinde ağ üzerinden taşınmasıdır.

## 002 · Metadata eşleştirmesi ve anahtar

Uzantısız dosya ile tam adına eklenen `.metadata` tek mantıksal yedektir. Kaynak dizininin görüntülenmesi için anahtar gerekmez. İsimdeki zamanın saat dilimi bilinmeyebilir. PostgreSQL sürümü ve nesne sayısı yalnızca arşiv okunduğunda gösterilir. Anahtar eksikse kullanıcı neyin eksik olduğunu görebilir. Anahtar veya şifresi çözülmüş kalıcı önbellek dağıtılmaz.

## 003 · Geri yüklemede iki ayrı yetki

Dosyayı listeleyebilmek hedefe yazma izni vermez. Hedef profilini operatör panelden seçer. Geçici PostgreSQL ortamını Compose sağlar. Hazırlık ve onay ayrı işlemlerdir. İlk pilotta yalnızca yeni nesne oluşturulur. Veritabanı yönetici hesabını hedef rolü olarak kullanma.

## 004 · İlk pilotun işletim modeli

Tek süreç ve tek operatör, küçük kurulumlar için yeterlidir. Çalışan başına bellekte tutulan planlar yeniden başlatmada geçersiz olur. Birden çok worker açılmadan önce ortak kuyruk, kilitler, kalıcı plan sürümleri ve iş kurtarma uygulanmalıdır. Üretime geçiş için proje planındaki yetkilendirme ve denetim gereksinimleri ayrıca değerlendirilir.

## 005 · Profil ve kimlik bilgisi yönetimi

Bir depolama alanı birden fazla kaynak grubunu barındırabilir. Kaynak isteğe bağlı olarak bir hedef seçer. Her hedef tek bir PostgreSQL veritabanına bağlanır. Hedef şema işlem sırasında değiştirilebilir. Bu ayrım, yedekleri veya hedefleri değiştirmeden bir eşlemenin kaldırılmasını sağlar.

Tek yazıcılı pilot, profilleri tek AES-GCM kaydı olarak saklar. Varsayılan depolama atomik olarak değiştirilen şifreli dosyadır. Harici uygulama PostgreSQL bağlantısı varsa aynı biçim orada saklanır. Anahtar ayrı tutulur. Birden fazla uygulama kopyasına geçmeden önce eşzamanlı güncellemeler, sürüm çakışmaları ve anahtar yenileme ele alınmalıdır.

## 006 · Bağlantı ve tarama ayarlarını profillerde tut

Tek bir genel kaynak ayarı birden fazla depolama alanının tarama ve anahtar tercihlerini karşılamaz. Kaynaklar, hedefler ve tarama kuralları için tek kayıt yeri şifreli profil deposudur. İlk parola yerel panelden belirlenir. Eski harici bağlantı listeleri kendiliğinden etkinleşmez.

Tek Compose dosyası güven sınırlarını belirler. Ana makinedeki dizinlere erişim, yalnızca salt okunur bağlanan köklerle sınırlıdır. Bu kökleri değiştirmek konteynerin yeniden oluşturulmasını gerektirir. Profil eklemek veya düzenlemek için servisleri yeniden başlatmak gerekmez. Hazırlık servisi dış ağa çıkmaz ve web uygulamasıyla Unix soketi üzerinden konuşur. Uzak hazırlık sunucuları desteklenirse bu karar yeniden değerlendirilmelidir.

## 007 · Tek kaynak akışı ve SSH dosyası

Klasörü eklemek taramayı başlatır. Veritabanına görünen ad veya varsayılan hedef atama aynı kaynak satırından yapılır. İki kayıt tipini korumak mevcut profillerin dönüştürülmesini önler. Uzak bağlantıda operatör dosyayı yerel panel üzerinden seçebilir. Bu durumda bağımsız olarak doğrulanmış sunucu parmak izi zorunludur. Anahtar şifreli profilde saklanır. Tarayıcıya geri gönderilmez. Sunucuda yönetilen anahtarlar için salt okunur dizin seçeneği korunur.

## 008 · shadcn ile tek sayfalı yönetim paneli

Katalog, profiller ve geri yükleme diyaloglarında tutarlı klavye kullanımı ve ortak bileşenler için React, TypeScript, shadcn ve Radix seçildi. Tailwind ve Vite yalnızca derleme sırasında çalışır. FastAPI aynı kökten statik dosyaları ve API’yi sunar. Ek bir Node.js servisi veya harici yazı tipi isteği gerekmez. Bu seçim bir npm kilit dosyası ve tarayıcı testi yükü getirir. Arayüz ayrı bir kökenden sunulacaksa oturum ve içerik güvenlik politikasını yeniden değerlendirin.

## 009 · Hedef rolü ve bağlantı güvenliği

2026-12-17 tarihli 013 numaralı karar bu kaydı kısmen günceller.

Bazı hedeflerde yalnızca yönetici hesabı kullanılabilir. Süper kullanıcı yetkisini PostgreSQL üzerinden sorgularız. Profil kaydında ve her aktarımda ayrı açık onay isteriz. Onay profil deposunda tutulmaz. Prova sonucu rolü ve yetki düzeyini içerir. Aktarımdan önce ve SQL işlemi içinde tekrar doğrulama yapılır. Çakışma engelleri her rolde geçerlidir.

TLS desteği test ve kayıt sırasında ayrı, kimlik bilgisi içermeyen PostgreSQL SSLRequest ile belirlenir. Bu işlem bir ek bağlantı gerektirir. TLS seçimi otomatik düşürülmez. Hata ayrıntıları bilinen kategorilerle sınırlanır. Çok kullanıcılı yetkilendirmeye geçilirse süper kullanıcı profillerinin kullanımı ayrıca kısıtlanmalıdır.

## 010 · Seçim düzeyinde bağımlılık denetimi

Nesne aktarımı kapsamı 2026-12-17 tarihinde 014 numaralı kararla değişti.

Tek tablo yüklemesi için arşivdeki sayısal nesne kimliklerinden sıralı tanım listesi oluşturulur. İlgisiz görünümler ve tablolar hazırlığa alınmaz. Tetikleyicilerin ve yabancı anahtarların dışlanması kullanıcı onayı gerektirir. Tam şema yüklemesinde bu seçenek kullanılmaz.

PostGIS arşivde yer alsa bile hedefte eksikse önce seçilen paket eklentisiz denenir. Hata sonrasında temiz ve PostGIS etkin bir prova ortamında başarı sağlanırsa eksik eklenti bildirimi gösterilir. İki prova da başarısız olursa ilk hata korunur. Ek maliyet başarısız paketlerde ikinci bir geçici veritabanıdır.

## 011 · Özel fonksiyona bağlı CHECK kısıtları

Nesne aktarımı kapsamı 2026-12-17 tarihinde 014 numaralı kararla değişti.

Bu kararın yerini 2026-12-17 tarihinde 012 numaralı karar aldı.

Tablo tanımı bir özel fonksiyona başvurduğunda tek başına yüklenemeyebilir. Ayrı onayla, yalnızca aynı şemadaki doğrudan fonksiyon bağımlılıkları geçici veritabanında tanımlanır. Veri yüklenmeden önce PostgreSQL kataloğundan doğrulanan ilgili CHECK kısıtları ve fonksiyonlar `RESTRICT` ile kaldırılır. Başka bir bağımlılık varsa prova durur. Kopyada bu denetimler uygulanmaz. Tam doğrulama gerektiğinde fonksiyonun bağımlılıkları ve hedefte çalıştırılma yetkileri ayrıca incelenmelidir.

## 012 · Fonksiyonları kısıtlarla birlikte taşıma

Nesne aktarımı kapsamı 2026-12-17 tarihinde 014 numaralı kararla değişti.

2026-12-17 tarihli 013 numaralı karar bu kaydı kısmen günceller.

Kısıtların çıkarılması hedefte veri bütünlüğünü zayıflatıyordu. Tek tablo ve tüm şema seçimleri artık aynı arşiv bağımlılıklarını izler. Hazırlıkta seçilen tanımların kullandığı fonksiyonlar ve şema seçiminde şemanın kendi fonksiyonları kurulur. Paket ikinci bir geçici veritabanında sınanır. Fonksiyon imzaları karşılaştırılır. Hedefte kod çalışabileceğinden operatör ayrı onay verir. Aynı adlı mevcut fonksiyonlar korunur. Metin içinde çözülen bağımlılıklar ve eklenti gereksinimleri otomatik aktarımın sınırıdır. Yeni bir dil veya yetki türü eklenmeden önce çalıştırma yetkileri yeniden incelenmelidir.

## 013 · Tek plan onayı ve bağımlılıkların yeniden kullanımı

Nesne aktarımı kapsamı 2026-12-17 tarihinde 014 numaralı kararla değişti.

2026-12-17 tarihinde 009 ve 012 kararlarının ayrı onay ve ad çakışması kuralları güncellendi. Profil kaydı rolü doğrular. Aktarımın tek onayı rolü, fonksiyonları ve hedefi kapsar. Aynı imzada PostgreSQL tarafından üretilen tanımlar sabit arama yolunda karşılaştırılır. Eşleşen fonksiyonlar ve açıklamaları uygulama listesinden çıkarılır. Tanım özetleri aktarım işlemi içinde yeniden denetlenir. Farklı tanımlar mevcut nesneyi değiştirmeden aktarımı durdurur.

Dış yabancı anahtarlar prova sırasında hedefin benzersiz anahtarlarından hazırlanan boş tablolarla sınanır. Satır eşleşmeleri hedefte aynı işlem içinde denetlenir. Dış ilişkilerin çıkarılması ayrı bir seçimdir. Çok kullanıcılı yetkilendirmeye geçilirse onay kapsamı yeniden değerlendirilmelidir.

## 014 · Yalnızca tablo değerlerini kopyalama

2026-12-17 tarihinde 010–013 kararlarındaki nesne aktarımı ve bağımlılık seçenekleri kaldırıldı. Seçim artık yalnızca tablo sütunları ve arşivdeki satırlardır. Anahtarların, kısıtların ve çalıştırılabilir tanımların taşınması kapsam dışıdır. `pg-query-python` ile PostgreSQL sözdizimini ayrıştırmak, iç içe ifadeler ve tırnaklı adlar içeren tanımları metin değişiklikleriyle düzenleme ihtiyacını kaldırır. Gerçek değer saklanmadığında işlem durur. Oluşan tablolar uygulamanın özgün doğrulama ve erişim kurallarını uygulamaz.

## 015 · Aynı şemadan çoklu tablo seçimi

2026-12-17 tarihinde tek tek prova ve onay gerektiren aktarımlar için ortak seçim eklendi. Arayüz her zaman seçilen tablo kimliklerini gönderir. Sunucu hepsini aynı şemada doğrular. Çakışma veya doğrulama hatası tüm aktarımı durdurur. Tablolar kaynak adlarını korur ve aynı hedef şemaya tek işlemde yazılır. Farklı şemalara dağıtım veya ayrı ad eşlemeleri gerekirse onay özetinin ve çakışma denetiminin kapsamı yeniden değerlendirilmelidir.

Tablo adlarıyla ilgili kural 2026-12-17 tarihinde 016 numaralı kararla güncellendi.

## 016 · Her tabloya ayrı hedef adı

2026-12-17 tarihinde aynı şema içindeki birden fazla tablo için hedef adlarının düzenlenmesi eklendi. Eşleme sıralamadan bağımsız olarak katalog kimliğine bağlıdır. Eksik, fazladan veya yinelenen eşlemeler reddedilir. Ad değiştiren tablolar önce hazırlık veritabanında geçici adlar alır. Bu ek adım iki tablonun adının karşılıklı değiştirilebilmesini sağlar. Onay ekranı provada doğrulanan kaynak ve hedef adlarıyla hedef başına satır sayısını gösterir. Birden fazla hedef şema desteği eklenirse benzersizlik denetimi şemayı da dikkate almalıdır.

## Yeni karar eklemek

Sonraki numarayı, problemi, kararı, bedelini ve yeniden değerlendirme koşulunu ekle. Bir karar değiştiğinde önceki kaydı tarih ve yeni kayıt bağlantısıyla işaretle.
