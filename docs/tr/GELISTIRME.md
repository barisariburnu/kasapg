# KasaPG geliştirme ve teslim kontrolü

PostgreSQL ayrıştırıcısı yerel kütüphane kullanır. Windows üzerinde Python testlerini Linux konteyneri veya WSL içinde çalıştırın.

## Yerel geliştirme

Python 3.13 veya daha yeni bir sürümle izole sanal ortamı depo dışında oluşturun. Etkinleştirdikten sonra proje kökünden çalışın. Python ile yerel çalıştırma için PostgreSQL 16 istemci araçlarının zstd desteğiyle PATH üzerinde bulunması gerekir. Docker imajı bu araçları içerir.

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
npm --prefix frontend ci
npm --prefix frontend run build
docker compose config --quiet
python tests/run_integration.py
```

Arayüz için Node.js 24 kullanın. Derleme TypeScript denetiminden sonra Vite ile çalışır. Çıktı `frontend/dist/` dizinine yazılır. Docker bu adımları kendi içinde çalıştırıp çıktıyı uygulamanın statik dosyalarına ekler. Arayüzü test ederken güncel kaynaklarla imajı yeniden derleyin.

Birim testleri geçici anahtar ve veri üretir. Entegrasyon testi Docker gerektirir. Rastgele bir Compose proje adı ve test parolalarıyla iki geçici PostgreSQL 16 + PostGIS sunucusu başlatır. Ağ içe kapalıdır. Test istemcisi sentetik bir arşiv üretir. Aktarım sonunda sadece bu test projesine ait kaynaklar kaldırılır. Başarısızlık durumunda ilk başarısız aşamayı düzeltin. Gerçek yedekleri veya özel ortam dosyalarını teste bağlamayın.

Web arayüzünü sınamak için aşağıdaki komutlarla yerel kurulumu doğrulayın. İlk parola oluşturma testi için ayrı bir Compose proje adı ve boş birimler kullanın. Mevcut kurulumu sıfırlamayın. Otomatik testlerdeki ayrı Compose dosyasını uygulama kurulumuna eklemeyin.

```sh
docker compose up -d --build --wait
docker compose ps
```

## Değişikliğe göre doğrulama

| Değişiklik | Ek kontrol |
|---|---|
| Kaynak ve şifreleme | Yerel ve SFTP örnekleri, eksik metadata, yanlış anahtar, bozuk parça, kaynağın değişmesi ve bağlantı reddi |
| Profiller | Şifreli dosya ve PostgreSQL ile yeniden açma, parola gizliliği, hedef değişikliği, SSH dosyasını yükleme ve gizleme, yanlış sunucu parmak izinin reddi, bağlı profili silme, aynı dosya adının farklı depolarda ayrılması, kaynağın varsayılan hedefi, TLS reddinde parolasız durma, süper kullanıcıda tek plan onayı, prova sonrası rol değişikliği |
| Katalog | Benzer adlar, Türkçe karakter, tanımsız veri girdisi ve TOC kimliği |
| Geri yükleme | Aynı şemadan üç tablonun ikisini seçin. Seçilmeyen tablo oluşmamalı, şema dışı kimlikler reddedilmeli ve prova sonrası çakışmada hiçbir tablo eklenmemeli. İki tablonun adını karşılıklı değiştirin ve satırların doğru hedefe gittiğini doğrulayın. Eksik eşleme, tekrarlanan ad ve 63 baytı aşan UTF-8 adları reddedilmelidir. Mevcut ve yeni şema, tablo adı değiştirme, boş tablo, eksik veri girdisi, PostGIS, kimlik değerleri, NULL, çakışma ve hata sonrası hedef durumu. Anahtar, kısıt, sayaç, varsayılan, indeks, fonksiyon ve tetikleyici oluşmadığını katalogdan kontrol edin. |
| Arayüz | İlk parola oluşturma, hatalı giriş, masaüstü ve mobil giriş, filtre, katalog ağacı, arama sırasında seçimi koruma, eşleşenleri topluca seçme, yedek değişiminde seçimi temizleme, yapılandırılmamış hedef, geçmiş ve çıkış. Uzun bir şifreli yedek listesinde sol panel bağımsız kaymalı, seçilen yerel arşivin tabloları otomatik yüklenmeli ve aktarım düğmesi görünür kalmalı. Açık ve koyu temayı, Ctrl+K aramasını, klavyeyle diyalog açıp kapatmayı ve alt yolda sayfa yenilemeyi sınayın. Konsol hatası ve yatay taşma olmamalı. |
| Dağıtım | Yalnızca web ve hazırlık servislerinin tanımlandığını doğrula. Derleme bağlamında yalnızca gerekli kaynakların olduğunu kontrol et. |
| Belgeler ve örnekler | Tüm bağlantılar açılmalı. Gerçek isim, arşiv adı, dizin, kimlik, adres, iç ağ bilgisi, olay zamanı, ekran görüntüsü ve gizli değer bulunmamalı. |

## Paylaşım öncesi

1. Git kullanılıyorsa `git status --short`, `git diff --check` ve `git diff --cached --name-only` ile kapsamı inceleyin. Yeni bir kaynak dosyası görünmüyorsa izin listelerini bilinçli güncelleyin. Daha önce izlenen dosyalar ignore kurallarından etkilenmez.
2. Ham çalışma dizinini paylaşmayın. Sadece incelenmiş proje dosyalarını paketleyin. Özel ayarlar, test çıktıları, bağımlılıklar, günlükler, arşivler ve kullanıcıya ait yerel dosyalar paketin dışında kalır.
3. Belgeleri ve test verilerini tümüyle sentetik tutun. Bir olayı anlatırken gerçek ortamdan alınan isimleri veya sayıları kullanmayın. Denetim sonuçlarında hassas değeri tekrar yazmayın.
4. Test kapsamı ve başarısızlıkları açıkça bildirin. Bekleyen işler için [proje planına](PROJE_PLANI.md), mevcut sınırlamalar için [README](README.md) dosyasına bakın.
