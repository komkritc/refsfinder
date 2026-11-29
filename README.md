# OpenAlex Paper Fetcher v1.0

<p align="center">
  <img src="images/main.png" width="80%" alt="API Usage Overview dashboard">
</p>

<p align="center">
  <img src="images/main2.png" width="80%" alt="Paper Explorer with PDF selection">
</p>

---

## เกี่ยวกับโปรแกรม

OpenAlex Paper Fetcher เป็นแอปพลิเคชัน GUI ที่สร้างด้วย PyQt6 สำหรับค้นหาบทความวิชาการจาก [OpenAlex](https://openalex.org/) จัดการเอกสารอ้างอิง และตรวจสอบไฟล์ BibTeX โดยข้อมูลการใช้งาน API จะถูกอ่านแบบสดจาก OpenAlex ไม่มีการใช้ข้อมูลจำลอง

---

## คุณสมบัติ

### การค้นหาและกรอง
- ค้นหาด้วยคำสำคัญหลายคำ (ทีละบรรทัด)
- กรองตามช่วงปีที่ตีพิมพ์
- กรองเฉพาะบทความที่มีบทคัดย่อ
- กรองเฉพาะบทความที่มีการอ้างอิง พร้อมเรียงตามจำนวนอ้างอิงจากมากไปน้อย
- กรองเฉพาะบทความประเภทบทความวารสาร (ไม่รวมวิทยานิพนธ์และบทความประชุม)
- แสดงความคืบหน้าและบันทึกการทำงานแบบเรียลไทม์

### แท็บ API Usage Overview
- เรียกข้อมูลจาก `https://api.openalex.org/rate-limit?fresh=1` แบบสด พร้อมปุ่ม Refresh และแสดงเวลาที่อัปเดตล่าสุด
- การ์ดแสดงงบประมาณรายวัน การใช้งานรายวัน งบคงเหลือ และเครดิตคงเหลือ พร้อมแถบความคืบหน้า
- สถิติเครดิต ตารางต้นทุนต่อ endpoint อัตราจำกัดต่อวินาที ข้อมูลบัญชี และการประมาณความสามารถในการค้นหา
- แสดงสถานะการเชื่อมต่อ ข้อผิดพลาด และการหมดเวลาแบบเข้าใจง่าย

### ตั้งค่าและการยืนยันตัวตน (แท็บ Settings)
- บันทึก OpenAlex API key ลงใน `RefsFinder.conf` ที่อยู่ในโฟลเดอร์โปรเจกต์ (ไฟล์นี้ไม่ถูกติดตามโดย git และถูกตั้งค่าสิทธิ์ 0600) หรือใช้ตัวแปรสภาพแวดล้อม `OPENALEX_API_KEY`
- นำเข้าข้อมูลยืนยันตัวตนจากคำสั่ง cURL ที่ก็อปปี้จาก Chrome DevTools โดยอ่านเป็นข้อความเท่านั้น ไม่มีการรันคำสั่ง
- แยก API key, `x-openalex-ui` และ browser cookie ออกจากกัน และตรวจวันหมดอายุของ JWT แบบในเครื่อง
- แสดงสถานะแบบปกปิดข้อมูลดังนี้: API key, UI token, cookies, การตรวจสอบการเชื่อมต่อ และเวลาที่ตรวจล่าสุด
- ลำดับการใช้งาน: key จาก Settings/สภาพแวดล้อม, key จาก cURL, UI token/cookie เฉพาะเมื่อ endpoint ต้องการจริง ๆ
- ปุ่มแทนที่ ลบ และตรวจสอบการเชื่อมต่อ credentials

### Paper Explorer และดาวน์โหลด PDF
- แสดงผลเป็นการ์ด พร้อมค้นหา ลบ และบันทึกการเปลี่ยนแปลง
- เลือกรายการทีละรายการหรือเลือกทั้งหมดที่แสดงอยู่ (Select all visible) แล้วกด **Download All Selected PDFs**
- เลือกโฟลเดอร์ปลายทางผ่านหน้าต่างเลือกโฟลเดอร์
- ดาวน์โหลดเบื้องหลัง สร้างชื่อไฟล์ที่ปลอดภัย ตรวจว่าไฟล์เป็น PDF จริง และสรุปผลแยกตามสถานะ

### BibTeX Validator
- ตรวจสอบไฟล์ `.bib` กับ Crossref และ OpenAlex แบบอิสระจากระบบค้นหา
- เปรียบเทียบชื่อเรื่อง ผู้แต่ง ปี วารสาร และ DOI อย่างโปร่งใส พร้อมคะแนนความเหมือนและคำอธิบาย
- ตรวจจับรายการซ้ำ และแสดงสถานะ เช่น `VALID`, `DOI NOT FOUND`, `PAPER NOT FOUND`, `POSSIBLE DUPLICATE`, `UNVERIFIED`
- ลบรายการที่ไม่ถูกต้องหรือซ้ำซ้อน ส่งออกรายงาน CSV/Excel และบันทึกเป็นไฟล์ `.bib` ใหม่
- ไฟล์ต้นฉบับไม่ถูกแก้ไขโดยอัตโนมัติ

---

## ภาพหน้าจอ

### แท็บ API Usage Overview
![API Usage Overview](images/main.png)

*แดชบอร์ดแสดงการใช้งาน OpenAlex API แบบสด พร้อมงบประมาณ เครดิต และต้นทุนต่อ endpoint*

### Paper Explorer
![Paper Explorer](images/main2.png)

*การ์ดแสดงผลเอกสาร พร้อมช่องเลือกสำหรับดาวน์โหลด PDF, Select all visible และปุ่มดาวน์โหลดทั้งหมด*

---

## ไฟล์ที่สร้างขึ้น

| ไฟล์ | คำอธิบาย |
|------|----------|
| `refs.bib` | บรรณานุกรมสำหรับ Overleaf/LaTeX |
| `refs_abstract.bib` | บรรณานุกรมพร้อมบทคัดย่อ |
| `refs_full.bib` | ข้อมูลเมตาครบถ้วน |
| `refs_with_summary.bib` | บรรณานุกรมพร้อมบทสรุปสำหรับ Aider |
| `papers.json` | ข้อมูลเมตาจาก OpenAlex |
| `papers.xlsx` | สเปรดชีตสำหรับกรองและจัดเรียง |
| `abstracts.md` | บทคัดย่อสำหรับการทบทวนวรรณกรรม |

---

## การติดตั้งและใช้งาน

ต้องการ Python 3.8 ขึ้นไป

```bash
git clone https://github.com/komkritc/refsfinder.git
cd refsfinder
python -m venv venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows
pip install -r requirements.txt
python mainGUI.py
```

รันชุดทดสอบ:

```bash
python -m unittest discover -s tests
```

---

## ความปลอดภัยและความเป็นส่วนตัว

- `RefsFinder.conf` ถูกเพิ่มใน `.gitignore` และไม่ควร Commit ขึ้น repository
- ข้อมูลลับจะไม่ถูกบันทึกใน log หรือแสดงผลแบบเต็มในหน้าต่างแอป
- การนำเข้า cURL เป็นการอ่านข้อความเท่านั้น ไม่มีการประมวลผลคำสั่ง shell
- วันหมดอายุของ JWT ถูกอ่านแบบในเครื่อง และไม่ถือว่าข้อมูลที่ถอดรหัสเป็นหลักฐานการใช้งานจริง
