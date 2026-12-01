# evcrm — ระบบขายรถ EV + เตือนต่อประกัน

เว็บหน้าร้านขายรถยนต์ไฟฟ้า + ระบบเก็บวันครบกำหนด พ.ร.บ. / ภาษี / ประกัน ของลูกค้าทุกคัน
แล้วส่งเตือนทาง LINE (สำรองด้วยอีเมล) ก่อนครบกำหนด เพื่อขายประกันปีถัดไป

```
evcrm/
├── backend/            FastAPI + SQLAlchemy + Alembic (Python 3.12)
│   ├── evcrm/          โค้ดหลัก (api/, services/, worker.py, seed.py, line_setup.py)
│   ├── alembic/        migrations
│   └── tests/          pytest (ไม่เรียก LINE / อีเมลจริง)
├── frontend/           Next.js 14 (หน้าร้าน, หลังร้าน /admin, หน้า LIFF)
├── docker-compose.yml  db + api + web + caddy
├── Caddyfile           reverse proxy + TLS อัตโนมัติ + basic-auth หลังร้าน
└── .env.example        ตัวแปรทั้งหมด (ห้าม commit ไฟล์ .env จริง)
```

## เส้นทาง URL (ผ่าน Caddy)

| URL | ไปที่ | หมายเหตุ |
|-----|------|---------|
| `/` | หน้าร้าน (Next.js) | แคตาล็อก + ฟอร์มจองทดลองขับ |
| `/liff/register` | หน้า LIFF (Next.js) | ใช้เป็น LIFF Endpoint URL |
| `/admin`, `/admin/import` | หลังร้าน (Next.js) | ล็อกด้วย basic-auth |
| `/admin/api/*` | API `/admin/*` | ล็อกด้วย basic-auth ทั้งที่ Caddy และที่ API |
| `/api/*` | API (ตัด `/api` ออก) | `/api/public/...`, `/api/liff/...` |
| `/line/webhook` | API | ตรวจ `X-Line-Signature` ก่อนทุกครั้ง |

## ตัวแปรใน `.env`

คัดลอก `cp .env.example .env` แล้วกรอก

| ตัวแปร | ใช้ทำอะไร |
|-------|----------|
| `APP_ENV` | `production` บนเซิร์ฟเวอร์ (บังคับให้ต้องมี `ADMIN_PASSWORD`, ปิดหน้า /docs) |
| `DOMAIN` | โดเมนร้าน เช่น `shop.example.com` — Caddy ขอใบรับรอง TLS ให้เอง |
| `PUBLIC_BASE_URL` | `https://` + โดเมน |
| `SHOP_NAME`, `SHOP_PHONE` | ชื่อร้าน/เบอร์ ที่ใส่ท้ายข้อความเตือน |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | ฐานข้อมูล (compose สร้าง `DATABASE_URL` ให้) |
| `DATABASE_URL` | ใช้เฉพาะตอนรัน API นอก docker |
| `ADMIN_USER`, `ADMIN_PASSWORD` | ล็อกอินหลังร้าน (API ตรวจ) |
| `ADMIN_PASSWORD_HASH` | bcrypt ของรหัสเดียวกัน (Caddy ตรวจ) — ดูวิธีสร้างด้านล่าง |
| `REMINDER_OFFSETS` | จุดเตือน (วันเทียบกับวันครบกำหนด) ค่าเริ่มต้น `-60,-30,-14,-7,0,7` |
| `REMINDER_OFFSETS_COMPULSORY` | จุดเตือนเฉพาะ พ.ร.บ./ภาษี ว่าง = ใช้ค่าเดียวกับด้านบน, ประหยัดโควตา: `-60,-30,-7,0` |
| `ROLLOVER_GRACE_DAYS` | เลยวันครบกำหนดกี่วันโดยไม่มีผล (ต่อ/ไม่ต่อ) แล้วปิดเป็น `lapsed` และเปิดปีถัดไปแบบประมาณการ (ค่าเริ่มต้น 30) |
| `LINE_CHANNEL_ID`, `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN` | Messaging API channel |
| `LINE_LIFF_ID`, `LINE_LOGIN_CHANNEL_ID` | LIFF app และ LINE Login channel ที่เป็นเจ้าของ LIFF (ใช้ตรวจ ID token) |
| `LINE_MONTHLY_QUOTA` | โควตาข้อความ/เดือนของแพ็กเกจ: Free 300, Basic 15000, Pro 35000 |
| `EMAIL_PROVIDER` | `resend` หรือ `brevo` (ว่าง = ปิดอีเมล) |
| `EMAIL_API_KEY` | API key ของผู้ให้บริการอีเมล |
| `EMAIL_FROM`, `EMAIL_FROM_NAME` | ผู้ส่ง เช่น `noreply@โดเมน` |
| `EMAIL_REPLY_TO` | อีเมลคนจริง ให้ลูกค้ากดตอบกลับได้ |
| `SMS_WEBHOOK_URL`, `SMS_WEBHOOK_TOKEN` | (ไม่บังคับ) เกตเวย์ SMS สำหรับส่ง OTP: ระบบ POST JSON `{"to","message"}` |
| `CONSENT_TEXT_VERSION` | เวอร์ชันข้อความยินยอม PDPA — **เปลี่ยนทุกครั้งที่แก้ข้อความ** ใน `backend/evcrm/consent_text.py` |

## รันบนเครื่องตัวเอง (พัฒนา)

ต้องมี Python 3.12+, Node 20+, PostgreSQL 16

```bash
# ฐานข้อมูล (หรือใช้ docker compose up -d db)
createuser -P evcrm && createdb -O evcrm evcrm

cd backend
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://evcrm:รหัส@localhost:5432/evcrm
alembic upgrade head
python -m evcrm.seed            # ข้อมูลตัวอย่าง (ลูกค้า 5 ราย + รุ่นรถ 3 รุ่น)
uvicorn evcrm.main:app --reload --port 8000
```

อีกเทอร์มินัล:

```bash
cd frontend
npm install
npm run dev                     # http://localhost:3000 (ส่ง /api และ /admin/api ไปที่ :8000 ให้เอง)
```

- ไม่ตั้ง `ADMIN_PASSWORD` และ `APP_ENV` ไม่ใช่ `production` → หลังร้านเปิดโดยไม่ถามรหัส (เฉพาะตอนพัฒนา)
- ทดสอบหน้า LIFF โดยไม่มี LINE: เปิด `http://localhost:3000/liff/register?dev_token=dev:Utest`
  รหัส OTP จะพิมพ์ใน log ของ API (`[dev] OTP for ...`)
- เอกสาร API อัตโนมัติ: `http://localhost:8000/docs`

## เอาขึ้นเว็บแบบเร็ว (สคริปต์เดียว)

ต้องมี: เซิร์ฟเวอร์ Ubuntu 22.04/24.04 (แนะนำ RAM 2 GB) และโดเมนที่ชี้ A record มาที่ IP ของเซิร์ฟเวอร์
เข้าเซิร์ฟเวอร์ในฐานะ root (DigitalOcean: กด Console ในหน้า droplet) แล้ววาง:

```bash
curl -fsSL https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/install.sh -o install.sh && EVCRM_DOMAIN=zeekr-pach.borntech.online bash install.sh
```

DNS ที่ต้องตั้งก่อน (ที่ผู้ให้บริการโดเมน): A record `@` และ `www` ชี้ไปที่ IP ของเซิร์ฟเวอร์
(`www.zeekr-pach.borntech.online` จะ redirect ไป `zeekr-pach.borntech.online` อัตโนมัติ)

สคริปต์จะถามชื่อโดเมนและเบอร์ร้าน สร้างรหัสฐานข้อมูลและรหัสหลังร้านให้เอง ติดตั้ง Docker เปิดเว็บ
ขอใบรับรอง HTTPS อัตโนมัติ และตั้ง cron ส่งเตือน 08:00 ทุกวัน — ตอนจบจะแสดงรหัสเข้าหลังร้าน ให้จดไว้
รันซ้ำเมื่อไหร่ก็ได้เพื่ออัปเดตเป็นโค้ดล่าสุด (ไฟล์ `.env` เดิมจะไม่ถูกแตะ)

### ถ้าโดเมนอยู่ที่ Cloudflare (zeekr-pach.borntech.online)

1. **DNS → Records**: เพิ่ม A `@` และ A `www` ชี้ไปที่ IP ของเซิร์ฟเวอร์
   ตั้ง Proxy status เป็น **DNS only (เมฆสีเทา)** ไว้ก่อน จนรันสคริปต์ติดตั้งเสร็จและเปิด https://zeekr-pach.borntech.online ได้
2. ถ้าจะเปิด Proxy (เมฆสีส้ม) ทีหลัง: **SSL/TLS → Overview** ตั้งเป็น **Full (strict)** ก่อน
   (ห้ามใช้ Flexible: จะวน redirect ไม่สิ้นสุด) แล้วค่อยเปลี่ยนเมฆเป็นสีส้ม
3. ใช้ Proxy แล้ว IP ลูกค้าในบันทึกความยินยอม PDPA ยังถูกต้อง: `Caddyfile` เชื่อเฉพาะ IP ของ Cloudflare
   ให้ส่ง `CF-Connecting-IP` และส่ง IP ที่เชื่อถือได้ต่อให้ API ทาง `X-Real-IP`
4. LINE webhook (`/line/webhook`) ใช้ได้ทั้งสองแบบ — ถ้าเปิด Bot Fight Mode / Under Attack mode แล้ว LINE กด Verify
   ไม่ผ่าน ให้สร้าง WAF rule ยกเว้น path `/line/webhook`

## ใช้คอมที่บ้าน/ร้านเป็นเซิร์ฟเวอร์ (ฟรี ผ่าน Cloudflare Tunnel)

ไม่ต้องมี IP สาธารณะ ไม่ต้องเปิดพอร์ตที่เราเตอร์ — Cloudflare ทำ HTTPS แล้วส่งต่อเข้าคอมผ่าน Tunnel
ใช้ได้ทั้ง Windows, Mac และ Linux

**ข้อควรรู้:** คอมต้องเปิดตลอด 24 ชม. และห้ามเข้าโหมด Sleep / ไฟดับหรือเน็ตหลุด = เว็บล่มชั่วคราว
(ระบบกลับมาเองเมื่อคอมเปิดใหม่ ถ้าตั้งให้ Docker Desktop เปิดอัตโนมัติตอนล็อกอิน)

1. ติดตั้ง **Docker Desktop** และใน Settings → General ติ๊ก *Start Docker Desktop when you sign in*
2. ปิด Sleep: Windows → Settings → System → Power → Sleep = *Never* / Mac → System Settings → Energy → *Prevent automatic sleeping*
3. **สร้าง Tunnel ใน Cloudflare:** Zero Trust → Networks → Tunnels → *Create a tunnel* → Cloudflared
   → ตั้งชื่อ `zeekr-pach` → เลือก **Docker** → คัดลอก token (ข้อความยาวหลัง `--token`)
   → แท็บ *Public Hostnames* Subdomain `zeekr-pach` · Domain `borntech.online` → Service **HTTP** → `caddy:80` (แบบเดียวกับ `cmms.borntech.online`)
   (ถ้ามี record ชื่อ `zeekr-pach` อยู่แล้วใน DNS ให้ลบก่อน — Cloudflare จะสร้าง record ของ Tunnel ให้เอง;
   ไม่ต้องทำ `www.` สำหรับ subdomain: ใบรับรองฟรีของ Cloudflare ไม่ครอบคลุมชื่อชั้นที่สอง)
4. **วางคำสั่งเดียว** — ดาวน์โหลดโค้ด สร้างไฟล์ตั้งค่า (ถามโดเมน เบอร์ร้าน token) และเปิดเว็บให้เอง:
   - Windows: เปิด **PowerShell** แล้ววาง
     ```
     irm https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/setup-windows.ps1 | iex
     ```
   - Mac: เปิด **Terminal** แล้ววาง
     ```bash
     curl -fsSL https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/setup-mac.sh -o setup-mac.sh && bash setup-mac.sh
     ```
   ติดตั้งไว้ที่ `C:\Users\<ชื่อ>\zeekr-pach` (Mac: `~/zeekr-pach`) — ไม่ใช้ Documents เพราะ OneDrive/iCloud จะซิงก์ไฟล์รหัสผ่านขึ้นคลาวด์
   ตอนจบจะแสดงที่อยู่เว็บ และรหัสหลังร้านอยู่ใน `.env` (บรรทัด `ADMIN_PASSWORD`) — **อัปเดตโค้ด: รันคำสั่งเดิมซ้ำ** (ไฟล์ `.env` และข้อมูลไม่หาย)

<details><summary>ทำเองทีละขั้น (แทนข้อ 4)</summary>

ดาวน์โหลด ZIP ของ branch `claude/vibrant-turing-jg1hs9` แตกไฟล์ เปิด PowerShell/Terminal ในโฟลเดอร์ `evcrm` แล้ว:

- สร้าง `.env`: `docker run --rm -it -v "${PWD}:/app" -w /app python:3.12-slim sh -c "pip install -q bcrypt && python deploy/make_env.py"`
  (Mac ใช้ `"$PWD:/app"`)
- เปิดระบบ: `docker compose -f docker-compose.yml -f docker-compose.tunnel.yml up -d --build`

</details>

ตัวส่งเตือน 08:00 อยู่ใน container `worker` (ไม่ต้องตั้ง cron) · อัปเดตโค้ด: รันคำสั่งในข้อ 4 ซ้ำ

## ติดตั้งบน DigitalOcean droplet

1. สร้าง droplet Ubuntu, ติดตั้ง Docker + compose plugin
2. ชี้ A record ของโดเมนมาที่ IP ของ droplet (ต้องทำก่อน Caddy จึงจะขอใบรับรองได้)
3. ตั้งเวลาเครื่องเป็นเวลาไทย (cron ใช้เวลาเครื่อง):
   ```bash
   sudo timedatectl set-timezone Asia/Bangkok
   ```
4. วางโค้ดไว้ที่ `/opt/evcrm`, สร้าง `.env` จาก `.env.example`
5. สร้าง hash รหัสหลังร้านให้ Caddy แล้วใส่ใน `ADMIN_PASSWORD_HASH` **ครอบด้วยเครื่องหมาย '...'** (ไม่งั้น docker จะอ่าน `$` เป็นตัวแปร):
   ```bash
   docker run --rm caddy:2-alpine caddy hash-password --plaintext 'รหัสเดียวกับ ADMIN_PASSWORD'
   ```
6. เปิดระบบ (API รัน `alembic upgrade head` ให้เองทุกครั้งที่สตาร์ต):
   ```bash
   docker compose up -d --build
   ```

## Migration

```bash
# บนเซิร์ฟเวอร์ (ปกติไม่ต้อง เพราะ API migrate ตอนสตาร์ต)
docker compose run --rm api alembic upgrade head

# สร้าง migration ใหม่หลังแก้ models.py (บนเครื่องพัฒนา)
cd backend && alembic revision --autogenerate -m "อธิบายการเปลี่ยนแปลง"
```

## ตัวส่งเตือนรายวัน (cron)

worker ทำ 3 อย่างตามลำดับ: ปิดกรมธรรม์ที่เลยกำหนดนานแล้ว → สร้างรายการเตือนที่ถึงวัน → ส่ง และบันทึก log

ลองดูก่อนว่าจะส่งอะไร (ไม่เขียนอะไรลงฐานข้อมูล ไม่ส่งจริง):

```bash
docker compose run --rm -T api python -m evcrm.worker run --dry-run
```

ติดตั้ง cron บน droplet (`crontab -e`) ให้รัน 08:00 ทุกวัน:

```
0 8 * * * cd /opt/evcrm && /usr/bin/docker compose run --rm -T api python -m evcrm.worker run >> /var/log/evcrm-worker.log 2>&1
```

- รันซ้ำในวันเดียวกันได้ ไม่ส่งซ้ำ (กุญแจไม่ซ้ำ `policy_id + offset_days + end_date`)
- มีล็อกกันรันซ้อน 2 ตัวพร้อมกัน
- ถ้ายังไม่ได้ตั้งค่า LINE หรืออีเมลเลย worker จะหยุดพร้อมแจ้งเตือน (ไม่ทำเครื่องหมายว่าข้าม)
- ทดสอบวันอื่น: `--date 2026-12-15 --dry-run`

## ตั้งค่า LINE

ทำตามเอกสารชุดที่ 2 ข้อ C จากนั้น:

1. **Messaging API channel** → ใส่ `LINE_CHANNEL_ID`, `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN` (long-lived)
2. **Webhook URL** = `https://โดเมน/line/webhook` → เปิด Use webhook → กด Verify ต้องขึ้น Success
3. ใน LINE Official Account Manager: **ปิดตอบกลับอัตโนมัติ** (ถ้าไม่ปิด บอทจะเงียบโดยไม่มี error)
   เปิดโหมดแชทไว้ได้ พนักงานตอบลูกค้าในแชทได้ตามปกติ ระบบแค่บันทึกข้อความเข้าประวัติลูกค้า
4. **LIFF app** (อยู่ใน LINE Login channel ใต้ Provider เดียวกัน):
   - Endpoint URL = `https://โดเมน/liff/register`
   - Scope = `profile` + `openid`
   - ใส่ `LINE_LIFF_ID` และ `LINE_LOGIN_CHANNEL_ID` (Channel ID ของ LINE Login channel)
5. ตรวจว่า token ใช้ได้ + ดูโควตา:
   ```bash
   docker compose run --rm api python -m evcrm.line_setup check
   ```
6. **Rich menu 3 ช่อง** (ต่อประกัน / นัดเข้าศูนย์ / คุยกับพนักงาน) รูปขนาด 2500×843 px แบ่ง 3 ช่องเท่ากัน:
   ```bash
   docker compose run --rm -v $PWD/menu.png:/menu.png api python -m evcrm.line_setup richmenu --image /menu.png
   # ยังไม่มีรูป: --placeholder (สีพื้น 3 ช่อง ไม่มีตัวหนังสือ ใช้ทดสอบเท่านั้น)
   ```
7. **QR code** สำหรับติดในรถ/ใบส่งมอบ: ใช้ QR ของลิงก์ `https://liff.line.me/<LIFF_ID>`
   (สแกนแล้วเปิดหน้าลงทะเบียนทันที ถ้ายังไม่ได้แอด OA ให้เปิด "Add friend option" ใน LIFF)

### ตอนส่งมอบรถ

ลูกค้าสแกน QR → เปิดหน้า "ลงทะเบียนรับประกันแบตเตอรี่ 8 ปี" → กรอกเบอร์ → ใส่รหัส 6 หลัก → ติ๊กความยินยอม 2 ช่อง

รหัส 6 หลักส่งทาง SMS (ถ้าตั้ง `SMS_WEBHOOK_URL`) → อีเมลของลูกค้า → ถ้าไม่มีทั้งคู่
พนักงานกดปุ่ม **"รหัส LINE"** ที่การ์ดลูกค้าในหน้าหลังร้าน แล้วบอกรหัสให้ลูกค้า (ใช้ได้ 10 นาที)

### โควตาข้อความ

- ส่ง push 1 ข้อความ = ใช้โควตา 1 ต่อผู้รับ 1 คน → ทุก push บันทึกใน `message_log` (`counts_quota=true`)
- การตอบกลับ (reply) เมื่อลูกค้ากดปุ่ม/พิมพ์มา **ไม่ใช้โควตา** → ทุกปุ่มใน Flex เป็น postback ที่ระบบตอบกลับฟรี
- หน้าหลังร้านแสดง "โควตา LINE เดือนนี้ ใช้ไป / ทั้งหมด" (`GET /admin/stats`, เพิ่ม `?live=1` เพื่อดึงตัวเลขจริงจาก LINE)
- เมื่อใช้ครบ `LINE_MONTHLY_QUOTA` หรือ LINE ตอบว่าเต็ม ระบบหยุดส่ง LINE ในรอบนั้นและส่งอีเมลแทน

## ตั้งค่าอีเมล

1. สมัคร Resend หรือ Brevo → ยืนยันโดเมน → เอา API key ใส่ `EMAIL_API_KEY`
2. ใส่ DNS ให้ครบ **SPF, DKIM, DMARC** ตามที่ผู้ให้บริการบอก (ไม่ใส่ = เมลเข้า junk)
3. `EMAIL_FROM=noreply@โดเมน` และ `EMAIL_REPLY_TO=อีเมลพนักงานจริง`

อีเมลใช้เมื่อ: ลูกค้าไม่ได้ผูก LINE, ส่ง LINE ไม่สำเร็จ, โควตา LINE หมด, และส่ง OTP

## กฎธุรกิจที่ระบบบังคับใช้

- ลูกค้า 1 คน : รถหลายคัน : กรมธรรม์หลายฉบับ — วันหมดอายุอยู่ที่ `policies` เท่านั้น ไม่มีบน `vehicles`
- **วันที่ประมาณการ**: รู้วันจดทะเบียนแต่ไม่รู้วันหมด พ.ร.บ./ภาษี → ระบบสร้างให้ `end_date` = วันครบรอบจดทะเบียนครั้งถัดไป, `is_estimated=true`
  ข้อความเตือนจะ **ขอให้ลูกค้าตรวจเล่มทะเบียนแล้วตอบกลับวันที่** แทนการยืนยันวันเอง
  พนักงานแก้วันที่ในหน้าหลังร้าน = ยืนยันแล้ว (`is_estimated=false`)
- **จุดเตือน** -60, -30, -14, -7, 0, +7 วัน ถ้าใส่ข้อมูลช้าจนพลาดหลายจุด ส่งเฉพาะจุดล่าสุด (ไม่ยิงรวดเดียวหลายข้อความ)
- **ความยินยอม**: พ.ร.บ. และภาษี (ภาระตามกฎหมาย) = ข้อความเพื่อการบริการ ส่งได้โดยไม่ต้องมีความยินยอมการตลาด
  ประกันภาคสมัครใจ / แบตเตอรี่ / เครื่องชาร์จ (ขายสินค้า) = การตลาด ส่งเฉพาะเมื่อมี `consents` purpose=marketing granted=true ล่าสุด
  ถ้าไม่มี → `status=skipped` พร้อมเหตุผลใน `error` · ลูกค้าที่ถอนความยินยอมเพื่อการบริการไว้ชัดเจนก็จะไม่ได้รับเช่นกัน
  (แก้การจัดกลุ่มได้ที่ `SERVICE_KINDS` ใน `backend/evcrm/models.py`)
- **ต่ออายุ** (`POST /admin/policies/{id}/renew`): ปิดฉบับเดิมเป็น `renewed` เปิดฉบับปีถัดไป ยกบริษัทประกันเดิมมา
- **ไม่ต่อ** (`POST /admin/policies/{id}/lost`): บันทึกเหตุผล และเปิดฉบับประมาณการปีหน้าไว้ เพื่อมีโอกาสเสนอใหม่
- เลยกำหนด `ROLLOVER_GRACE_DAYS` วันโดยไม่มีผล → `lapsed` + เปิดปีถัดไปแบบประมาณการอัตโนมัติ

## API หลัก

| Method | Path | |
|--------|------|-|
| POST | `/public/leads` | ฟอร์มหน้าร้าน → `leads_raw` (source=storefront) |
| GET | `/public/vehicles` | แคตาล็อก (ตาราง `catalog_models`, แยกจากรถลูกค้า) |
| GET | `/liff/config` · POST `/liff/otp` · POST `/liff/register` | ลงทะเบียนผ่าน LIFF |
| POST | `/line/webhook` | LINE webhook |
| GET | `/admin/expiring?days=60` | รายการโทรตาม `end_date` |
| CRUD | `/admin/customers`, `/admin/vehicles`, `/admin/policies` | |
| POST | `/admin/policies/{id}/renew` · `/lost` | |
| POST | `/admin/leads_raw/import` · GET `/admin/leads_raw` · POST `/{id}/promote` · `/{id}/discard` | นำเข้าข้อมูลเก่า |
| GET | `/admin/stats` | อัตราต่ออายุ, ค่าคอม, โควตา LINE |
| GET | `/admin/customers?stage=new\|booked\|existing` · `/admin/customers/counts` | กรองตามกลุ่ม · จำนวนแต่ละกลุ่ม |
| POST | `/admin/customers/{id}/stage` `{stage, note}` | ย้ายกลุ่มลูกค้า (เก็บลงประวัติ) |
| POST | `/admin/customers/{id}/handover-code` | รหัสลงทะเบียนสำหรับพนักงานหน้าร้าน |
| GET | `/admin/pdpa/export/{customer_id}` | ไฟล์ JSON ข้อมูลทั้งหมดของลูกค้า |
| DELETE | `/admin/pdpa/{customer_id}?mode=anonymize\|hard` | ลบข้อมูลตามคำขอ |

**PDPA delete** ค่าเริ่มต้น `anonymize`: ลบชื่อ เบอร์ อีเมล LINE ที่อยู่ ทะเบียนรถ เลขกรมธรรม์ ประวัติการคุย
แถวนำเข้า และ OTP — เก็บยอดขาย/เบี้ย/ค่าคอมไว้สำหรับบัญชี และหยุดการติดต่อทั้งหมด
`mode=hard` ลบลูกค้าและทุกอย่างที่ผูกอยู่ทิ้งทั้งหมด

## สำรองข้อมูล (ทุกคืนอัตโนมัติ)

container `backup` สำรองฐานข้อมูลทุกคืน 02:30 (ถ้าคอมปิดอยู่ตอนนั้น จะสำรองทันทีที่เปิดเครื่อง) ตรวจว่าไฟล์อ่านกลับได้จริง
และเก็บย้อนหลัง 14 วัน — ไฟล์อยู่ที่โฟลเดอร์ `backups` ข้าง ๆ โฟลเดอร์ `evcrm`
(คอมในร้าน: `C:\Users\<ชื่อ>\zeekr-pach\backups`, เซิร์ฟเวอร์: `/opt/born-tech/backups`) อัปเดตโค้ดแล้วไฟล์ไม่หาย

- **ต้องมีสำเนานอกเครื่องด้วย:** ดิสก์เสีย = ไฟล์สำรองบนดิสก์เดียวกันหายด้วย ตั้ง `BACKUP_DIR` ใน `.env` ไปไดรฟ์อื่น
  หรือคัดลอกโฟลเดอร์ `backups` ไปไว้ที่อื่นเป็นประจำ (ไฟล์มีข้อมูลส่วนบุคคลของลูกค้า — เก็บในที่ที่มีแต่ร้านเข้าถึง)
- ดูสถานะ: คอลัมน์ STATUS ของ `backup` ใน `docker compose ps` เป็น `healthy` = มีไฟล์ใหม่ภายใน 26 ชม.

คำสั่ง (รันในโฟลเดอร์ `evcrm`; คอมในร้านเติม `-f docker-compose.yml -f docker-compose.tunnel.yml` หลัง `docker compose`):

```bash
docker compose exec backup sh /backup.sh now        # สำรองทันที
docker compose exec backup sh /backup.sh list       # ดูไฟล์ที่มี
```

**กู้คืน** (แทนที่ข้อมูลทั้งหมดด้วยไฟล์ที่เลือก — ระบบสำรองข้อมูลปัจจุบันให้ก่อนอัตโนมัติ):

```bash
docker compose stop api worker
docker compose exec backup sh /backup.sh restore evcrm-20261201-023000.dump --yes
docker compose start api worker
```

ทดสอบกู้คืนอย่างน้อยเดือนละครั้ง (กู้ลงคอมอีกเครื่องได้) — สำรองที่ไม่เคยลองกู้ ถือว่ายังไม่มี

## นำเข้าข้อมูลลูกค้าเดิม

หน้า `/admin/import`: คัดลอกแถวจาก Google Sheet (รวมหัวตาราง) วางแล้วกด "นำเข้า"
ข้อมูลเข้าตาราง `leads_raw` ทันทีโดยไม่ตรวจอะไร (นำเข้าไม่มีวันล้ม) จากนั้นตรวจและกด "ยืนยันเป็นลูกค้า" ทีละแถว
ระบบเดาช่องจากหัวตาราง (ชื่อ, เบอร์โทร, รุ่นรถ, ทะเบียน, วันจดทะเบียน, วันหมด พ.ร.บ. ...) และอ่านวันที่ พ.ศ. ได้ เช่น `15/03/2567`
เบอร์ซ้ำกับลูกค้าเดิม → รวมเข้าคนเดิม

### กลุ่มลูกค้า (ลูกค้าใหม่ / ลูกค้าจอง / ลูกค้าเก่า)

| กลุ่ม | ความหมาย |
|-------|----------|
| 1. ลูกค้าใหม่ | สนใจ / ขอทดลองขับ / สอบถาม (ยังไม่จอง) |
| 2. ลูกค้าจอง | จองรถแล้ว รอรับรถ |
| 3. ลูกค้าเก่า | มีรถแล้ว — ระบบเตือนต่อ พ.ร.บ. / ภาษี / ประกัน |

- ตอนนำเข้า เลือกกลุ่มได้ทุกแถว ระบบเลือกให้ก่อน: มีข้อมูลรถ → ลูกค้าเก่า, ไม่มี → ลูกค้าใหม่
- ถ้าใน Sheet มีคอลัมน์ `กลุ่มลูกค้า` (หรือ `สถานะ`) ใส่ `ลูกค้าใหม่` / `ลูกค้าจอง` / `ลูกค้าเก่า` หรือเลข `1` / `2` / `3` ระบบอ่านให้เลย
- หน้าลูกค้ามีแท็บแยก 3 กลุ่มพร้อมจำนวน ลิงก์ตรงไปกลุ่มได้ เช่น `/admin/customers?stage=booked`
- ย้ายกลุ่มได้ที่หน้าลูกค้าแต่ละคน ใส่หมายเหตุได้ (เช่น รายละเอียดการจอง) และเก็บลงประวัติทุกครั้ง
- เพิ่มรถให้ลูกค้า → ย้ายเป็นลูกค้าเก่าอัตโนมัติ
- ข้อมูลเดิมก่อนอัปเดตนี้: คนที่มีรถ → ลูกค้าเก่า, ที่เหลือ → ลูกค้าใหม่

## ให้ Google เจอร้าน (SEO)

หน้าเว็บส่งข้อมูลให้ Google ครบแล้ว: ชื่อหน้า/คำอธิบายที่มีคำว่า "ZEEKR ศรีนครินทร์" และชื่อรุ่น,
ข้อมูลร้านแบบ schema.org `AutoDealer` (ที่อยู่ พิกัดแผนที่ แบรนด์ รุ่นรถ), `/sitemap.xml`, `/robots.txt` (กันหลังร้านไม่ให้ถูกเก็บ)
ลิงก์ทั้งหมดใช้โดเมนจาก `DOMAIN` ใน `.env` (หรือตั้ง `SITE_URL` เอง)

สิ่งที่เจ้าของร้านต้องทำเอง (ระบบทำแทนไม่ได้):
1. **Google Search Console** → เพิ่ม property แบบ Domain `borntech.online` → ยืนยันผ่าน Cloudflare (กดปุ่มอัตโนมัติ)
   → ส่ง sitemap `https://zeekr-pach.borntech.online/sitemap.xml` → "ขอการจัดทำดัชนี" หน้าแรก
2. **Google Business Profile** (business.google.com) → สร้างร้าน ZEEKR SRINAKARIN BY PACH ที่อยู่เดียวกับเว็บทุกตัวอักษร
   หมวด "ตัวแทนจำหน่ายรถยนต์" ใส่ลิงก์เว็บ เบอร์ เวลาเปิด รูปโชว์รูม → ยืนยันตัวตน — นี่คือสิ่งที่ทำให้ขึ้นบนแผนที่เวลาค้น "zeekr ใกล้ฉัน"
3. ขอรีวิวจากลูกค้าที่รับรถแล้วใน Google Maps และใส่ลิงก์เว็บใน LINE OA / Facebook ของร้าน
4. เว็บลิงก์ไปเพจ Facebook แล้ว (`SHOP_FACEBOOK_URL` ใน `.env` เปลี่ยนได้) — ฝั่งเพจต้องใส่ลิงก์เว็บกลับมาที่ "เกี่ยวกับ > เว็บไซต์" ด้วย
   และใส่ลิงก์เพจใน Google Business Profile ช่องโซเชียลมีเดีย ทั้งสามที่ต้องใช้ชื่อ ที่อยู่ และเบอร์เดียวกัน

## ทดสอบ

```bash
cd backend
pytest                                         # SQLite ชั่วคราว
TEST_DATABASE_URL=postgresql+psycopg://... pytest   # ทดสอบกับ Postgres จริง
```

ครอบคลุม: การคำนวณจุดเตือน, ไม่ส่งซ้ำเมื่อรันซ้ำ, วันที่ประมาณการและการเลื่อนไปปีถัดไป,
ด่านความยินยอม, การตรวจลายเซ็น webhook, LIFF/OTP, โควตา, อีเมล, PDPA
เทสต์ทุกตัวถูกบล็อกไม่ให้ออกอินเทอร์เน็ต — LINE และอีเมลถูกจำลองด้วย `httpx.MockTransport`

Frontend: `cd frontend && npm run typecheck && npm run build`

## ติดตามหน้ารุ่นรถของ ZEEKR

`backend/evcrm/sitewatch.py` อ่านหน้า zeekrlife.com/th-th/models/(009, x, 7x) แล้วเทียบกับข้อมูลครั้งก่อน
(`backend/evcrm/data/zeekr_snapshot.json`): สเปกแต่ละรุ่นย่อย ตัวเลขเด่น มิติตัวถัง ข้อความบนหน้า และรูป

```bash
python -m evcrm.sitewatch check              # รายงานอย่างเดียว ไม่แก้อะไร (exit 3 = มีการเปลี่ยนแปลง)
python -m evcrm.sitewatch check --save       # ยอมรับข้อมูลใหม่เป็นจุดอ้างอิง
python -m evcrm.sitewatch import-catalog     # นำสเปกเข้าแคตาล็อก (ไม่แตะราคาและรูปที่ร้านใส่เอง)
```

- หน้าผู้ผลิตไม่มีราคา → ใส่ราคาเองผ่าน `PATCH /admin/catalog/{id}`
- เซิร์ฟเวอร์ต้องออกอินเทอร์เน็ตไปที่ `www.zeekrlife.com` ได้ (และ `www.datocms-assets.com` สำหรับรูป)

### รูปรถ

รูปที่หน้าร้านใช้ เลือกไว้ใน `backend/evcrm/data/zeekr_images.json` (ต่อรุ่น: รูปตัดพื้นหลัง 1 รูป + ภาพถ่าย 2 รูป)

```bash
python -m evcrm.sitewatch fetch-images   # ดาวน์โหลด (ย่อเป็น webp) ไปที่ frontend/public/cars/ แล้วผูกกับแคตาล็อก
python -m evcrm.sitewatch apply-images   # ผูกรูปที่ดาวน์โหลดไว้แล้วกับแคตาล็อก (ไม่ใช้เน็ต) เช่นหลังลงฐานข้อมูลใหม่
```

- รูปเก็บบนเซิร์ฟเวอร์ของร้านเอง ไม่ลิงก์ตรงไปเว็บผู้ผลิต: ผู้ผลิตเปลี่ยน URL รูปก็ไม่หาย
- `backend/evcrm/data/cars_manifest.json` บันทึกว่าแต่ละรูปมาจาก URL ไหน (API ใช้ไฟล์นี้ผูกรูปกับแคตาล็อก)
- ถ้าการตรวจรายวันรายงานว่ารูปเปลี่ยน หรือคำสั่งแจ้งว่า "ไม่พบรูป" ให้แก้ชื่อไฟล์ใน `zeekr_images.json` แล้วรัน `fetch-images` ใหม่
- ใช้รูปของผู้ผลิตตามสิทธิ์ของตัวแทนจำหน่าย ตรวจเงื่อนไขในสัญญาตัวแทนกับ ZEEKR ด้วย

## ข้อมูลหน้าร้าน

ตั้งใน `.env`: `SHOP_NAME`, `SHOP_PHONE`, `SHOP_PROVINCE`, `SHOP_ADDRESS`, `SHOP_HOURS`, `SHOP_MAP_URL`, `LINE_ADD_URL`
ค่าที่ว่างจะไม่แสดงบนเว็บ (ตอนรัน `npm run dev` จะเห็นเป็นช่องสีส้ม `[SHOP_ADDRESS]` เพื่อเตือนว่ายังไม่ได้ใส่)
แนวดีไซน์และ token สี/ฟอนต์ทั้งหมดอยู่ใน `frontend/DESIGN.md`

## หมายเหตุ

- แคตาล็อกตั้งต้นมาจาก snapshot ของหน้า ZEEKR 009 (ยังไม่มีราคา) แก้/เพิ่มผ่าน `POST/PATCH /admin/catalog`
- ราคาแพ็กเกจ LINE OA เปลี่ยนได้ ตรวจหน้า LINE for Business ก่อนตั้ง `LINE_MONTHLY_QUOTA`
