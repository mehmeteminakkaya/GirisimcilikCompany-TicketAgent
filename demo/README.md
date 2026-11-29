# Köprü demo sitesi

Kaydırdıkça durak durak oynayan bir tanıtım filmi (Blender renderleri) ve sonunda canlı ürün: solda ajanın ekranı, sağda
müşterinin telefonu. Ajanın kendi Python kodu (`agent/src/kopru`) tarayıcıda, WebAssembly içinde sahte sandbox'a
karşı çalışır; anlayıcı kural tabanlıdır. Gerçek sandbox'a istek gitmez.

```powershell
npm install
npm run dev     # http://127.0.0.1:5199
npm run build   # dist/ klasörü statik olarak her yere konabilir
```

Ajan kodu değişince `npm run prep` yeniden paketler.

## Film

Giriş filmi ile Akış sekmesi hazır video kullanır (`public/video/`). Yalnızca renderler değişirse yeniden üretilir.
`film/out/` ve `film/web/` git'e girmez; Blender 5.2 ve RTX ile yaklaşık 40 dakika sürer. Sonunda:
`python tools/webp.py`, ardından `python tools/video.py` (`pip install imageio-ffmpeg pillow`).

```powershell
python film/textures.py
```

```powershell
foreach ($s in "duo","sea","water","spiral","open") { & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python film/film.py -- $s 1600 64 }
```

```powershell
foreach ($f in "flat-full","flat-blank") { & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python film/flat.py -- $f 2400 160 }
```

```powershell
python tools/webp.py
```

```powershell
python tools/video.py
```

## Akış sekmesi

Her şerit bir müşteridir: hepsi aynı anda işlenir, sonuç şeridin ucunda belirir (bilet satıldı, takibe alındı,
vazgeçti, temas edilmedi). Varsayılan olarak kayıtlı koşudan örnek oynar (`src/kayit.json`, ajanın gerçek
çıktısı; ekranda "Kayıtlı koşudan" yazar). "Canlı koştur" ajanı o cihazda çalıştırır. Ajan değişince:
`npm run prep`, sonra `node tools/kayit.mjs`.

## Sunum kısayolları

- Tanıtım: kaydırma, dokunma, tıklama, PageDown ya da ok tuşu bir sonraki durağa kadar oynatır; geri tuşu döner. `#canli` adresi doğrudan ürüne açılır.
- Canlı ürün: boşluk oynatır, sağ-sol ok sonraki-önceki söz.
- "Sen konuş" müşteriyi sana verir, "Devral" oynayan konuşmayı o andan sürdürür.

## Telefonda

Dik ve dar ekranda iki cihaz "Telefon / Ajan" sekmesiyle tam boy gösterilir. Aynı ağdaki bir telefondan denemek
için (sunucuyu yerel ağa açar):

```powershell
npx vite --port 5200 --host
```

## Denetim

`node tools/check.mjs` ve `node tools/check.mjs mobil` (sunucu açıkken): giriş filminin akıcılığı, bütün düğmeler,
sekmeler, akış şeritleri, "Sen konuş", telefonun ekran değiştirme sayısı ve pencere oranlarında cihazların sığması.

## Önceki tasarımlar

`v1-yedek/`, `v2-yedek/`, `v3-yedek/` yalnızca yerelde durur.

## Yayın

Adres: https://kopru-mdcb.vercel.app (QR: `qr/kopru-qr.png`, baskı için `qr/kopru-qr.svg`).

```powershell
npm run yayinla
```

Her yayın aynı adrese gider; QR değişmez. Yayınlayan makinede `vercel login` yapılmış olmalı.

