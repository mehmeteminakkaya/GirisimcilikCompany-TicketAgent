"""Sitenin kalıcı adresi için QR kodu üretir ve okuyarak doğrular."""
import pathlib

import cv2
import qrcode
import qrcode.image.svg

URL = "https://kopru-mdcb.vercel.app"
out = pathlib.Path("qr")
out.mkdir(exist_ok=True)
q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, box_size=48, border=4)
q.add_data(URL)
q.make(fit=True)
q.make_image(fill_color="#1c1b19", back_color="#ffffff").save(out / "kopru-qr.png")
q.make_image(image_factory=qrcode.image.svg.SvgPathImage).save(out / "kopru-qr.svg")
img = cv2.imread(str(out / "kopru-qr.png"))
for w in (img.shape[1], 600, 240):
    read = cv2.QRCodeDetector().detectAndDecode(cv2.resize(img, (w, w), interpolation=cv2.INTER_AREA))[0]
    print(w, "px okunan:", read, "doğru" if read == URL else "HATALI")
print(img.shape)
