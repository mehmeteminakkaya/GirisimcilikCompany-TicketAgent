// Siteyi derleyip Vercel'deki aynı projenin üretim adresine yayınlar: npm run yayinla
// Adres değişmez, dolayısıyla QR kodu da geçerli kalır.
import { execSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const PROJE = "kopru-mdcb";
const calistir = (komut, cwd) => execSync(komut, { stdio: "inherit", cwd });

calistir("npm run build");
// Derleme dist/ klasörünü silip yeniden kurar; proje bağlantısı her seferinde yeniden yazılır.
calistir(`vercel link --yes --project ${PROJE}`, "dist");
mkdirSync("dist", { recursive: true });
writeFileSync("dist/vercel.json", JSON.stringify({ framework: null }));
calistir("vercel deploy --prod --yes", "dist");
