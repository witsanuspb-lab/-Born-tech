# หน้าร้านบน claude.ai

หน้าเว็บแบบหน้าเดียว (ไม่ต้องมีเซิร์ฟเวอร์) เผยแพร่ที่ https://claude.ai/artifact/QuXLCyXJU84EvyCZ7QeVdE

- `template.html` — หน้าตา (โทนเดียวกับ `frontend/DESIGN.md`)
- `build_page.py <site-dir> template.html` — สร้าง `index.html` จาก `<site-dir>/data.json`
  (data.json มาจาก `evcrm.sitewatch` snapshot + รูปใน `frontend/public/cars`)

ข้อจำกัด: ไม่มีฟอร์มเก็บข้อมูลลูกค้า (ผู้เข้าชมทั่วไปบันทึกข้อมูลบน claude.ai ไม่ได้), ไม่มีระบบเตือน LINE —
ระบบเต็ม (ฟอร์ม, หลังร้าน, เตือนต่อประกัน) ต้องรันด้วย docker compose ตาม README หลัก
