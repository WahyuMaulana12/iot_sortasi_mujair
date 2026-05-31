import cv2
from ultralytics import YOLO
from gpiozero import DigitalInputDevice, OutputDevice, Servo
from time import sleep
import os
import requests

# --- HIDUPKAN WARNING SIKAP SUPAYA SHELL BERSIH ---
os.environ["QT_LOGGING_RULES"] = "*.debug=false;*.warning=false"
os.environ["XDG_SESSION_TYPE"] = "xcb"

MODEL_PATH = "best.pt"

if not os.path.exists(MODEL_PATH):
    print(f"\n[ERROR] File model '{MODEL_PATH}' tidak ditemukan!")
    exit()

print(f"\n[INFO] Memuat Model AI: {MODEL_PATH}...")
model = YOLO(MODEL_PATH)
# --- KONFIGURASI PIN UTAMA HARDWARE ---
sensor_ir = DigitalInputDevice(23)
relay = OutputDevice(17)
servo_360 = Servo(18, min_pulse_width=1.0/1000, max_pulse_width=2.0/1000)

# PIN TIMBANGAN (Wadah A dan Wadah B AKTIF DUA-DUANYA)
dout_A = DigitalInputDevice(5)
sck_A = OutputDevice(6)
dout_B = DigitalInputDevice(24)
sck_B = OutputDevice(25)

# NILAI HASIL KALIBRASI TIMBANGAN (Sesuaikan dengan aslinya nanti)
cal_factor_A = -100.3 
cal_factor_B = -104.1 

nilai_nol_A = 0
nilai_nol_B = 0
waktu_buka  = 0.53  
waktu_tutup = 0.53
# --- FUNGSI PEMBACAAN SENSOR BERAT ---
def read_raw_hx711(dout_pin, sck_pin):
    timeout = 0
    while dout_pin.value == 1:
        sleep(0.001)
        timeout += 1
        if timeout > 500: return None
            
    raw_data = 0
    for _ in range(24):
        sck_pin.on()
        raw_data = (raw_data << 1) | dout_pin.value
        sck_pin.off()
        
    sck_pin.on()
    sck_pin.off()
    
    if raw_data & 0x800000:
        raw_data -= 0x1000000
    return raw_data
def ambil_berat_riil(grade):
    total, count = 0, 0
    d_pin = dout_A if grade == "Grade A" else dout_B
    s_pin = sck_A if grade == "Grade A" else sck_B
    n_nol = nilai_nol_A if grade == "Grade A" else nilai_nol_B
    c_factor = cal_factor_A if grade == "Grade A" else cal_factor_B
    
    for _ in range(10):
        val = read_raw_hx711(d_pin, s_pin)
        if val is not None: total += val; count += 1
    if count == 0: return 0.0
    
    # RUMUS BERAT BERSIH
    hasil = ((total / count) - n_nol) / c_factor
    
    # TEMBOK 0 GRAM (Mengabaikan debu/getaran di bawah 8 gram)
    if -8.0 < hasil < 8.0: 
        hasil = 0.0
        
    # Mengembalikan nilai absolut agar tidak ada angka minus
    return round(abs(hasil), 1)
def tare_semua_timbangan():
    global nilai_nol_A, nilai_nol_B
    print("\n[SENSOR] Tare KEDUA Timbangan (Kosongkan Wadah!)...")
    sleep(1.0)
    
    tot_A, c_A = 0, 0
    for _ in range(15):
        v = read_raw_hx711(dout_A, sck_A)
        if v is not None: tot_A += v; c_A += 1
        sleep(0.01)
    nilai_nol_A = tot_A / c_A if c_A > 0 else 0
    
    tot_B, c_B = 0, 0
    for _ in range(15):
        v = read_raw_hx711(dout_B, sck_B)
        if v is not None: tot_B += v; c_B += 1
        sleep(0.01)
    nilai_nol_B = tot_B / c_B if c_B > 0 else 0
    print("[SENSOR] Tare Selesai! Wadah A & B Set ke 0 gram.\n")
    # --- KONFIGURASI KAMERA ---
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_FPS, 15)

relay.on()
servo_360.detach()
tare_semua_timbangan()
print("Sistem Siap! Conveyor berjalan...")

# --- LOOPING UTAMA ---
try:
    while True:
        ret, frame = cap.read()
        if not ret: break

        results = model.predict(source=frame, conf=0.5, save=False, show=False, verbose=False)
        ikan_terdeteksi = False
        panjang_cm = 0.0
        lebar_cm = 0.0
        if len(results[0].boxes) > 0:
            frame = results[0].plot()
            box = results[0].boxes[0]
            
            # AMBIL DIMENSI KOTAK YOLO (PIKSEL)
            box_width_px = float(box.xywh[0][2])   # Membujur (Panjang Ikan)
            box_height_px = float(box.xywh[0][3])  # Melintang (Lebar/Tinggi Perut Ikan)
            
            # KONVERSI PIKSEL KE CM (Ganti 0.04 dengan hasil ukur penggaris)
            faktor_konversi = 0.04  
            panjang_cm = round(box_width_px * faktor_konversi, 1)
            lebar_cm = round(box_height_px * faktor_konversi, 1)
            ikan_terdeteksi = True

        # =======================================================
        # PROSES SORTING (IR AKTIF + IKAN ADA)
        # =======================================================
        if sensor_ir.value == 0 and ikan_terdeteksi:
            print("\n[IR ALERT] Ikan melintas! Motor conveyor berhenti.")
            relay.off()
            sleep(0.5)
            # LOGIKA KLASIFIKASI TABEL DOSEN (P >= 19.0 DAN L >= 7.5)
            if panjang_cm >= 19.0 and lebar_cm >= 7.5:
                grade_ikan = "Grade A"
            else:
                grade_ikan = "Grade B"

            print(f" HASIL CITRA: {grade_ikan} (P: {panjang_cm} cm, L: {lebar_cm} cm)")

            # EKSEKUSI JALUR GRADE A
            if grade_ikan == "Grade A":
                print("=> [MATCH] Membuka portal Grade A...")
                servo_360.value = -1.0
                sleep(waktu_buka)
                servo_360.value = 0.0
                sleep(0.1)
                servo_360.detach()         
                
                while sensor_ir.value == 0: 
                    sleep(0.05)
                relay.on()
                print("[SISTEM] Portal ditahan TERBUKA 6 detik (aman)...")
                sleep(6.0) # JEDA AMAN TAMBAK
                
                print("[SENSOR] Mengukur berat asli Load Cell A...")
                berat_riil = ambil_berat_riil("Grade A") 
                
                print("=> [SISTEM] Menutup kembali portal Grade A...")
                servo_360.value = 1.0
                sleep(waktu_tutup)
                servo_360.value = 0.0
                sleep(0.5)
                servo_360.detach()
                
            # EKSEKUSI JALUR GRADE B
            else:
                print("=> [MATCH] Portal TETAP MENUTUP. Masuk Jalur B.")
                servo_360.value = 0.0
                sleep(0.1)
                servo_360.detach()
                relay.on()
                while sensor_ir.value == 0: 
                    sleep(0.05)
                sleep(3.0) 
                
                print("[SENSOR] Mengukur berat asli Load Cell B...")
                berat_riil = ambil_berat_riil("Grade B")

            # FORMAT KIRIM DATA KE WEBSITE
            ukuran_gabungan = f"P: {panjang_cm} x L: {lebar_cm}"
            print(f"=> [SISTEM] Mengirim data ({ukuran_gabungan}, {berat_riil} gr)")
            
            # Sesuaikan IP Laptop
            url_api = "http://wahyuadminmujaer.my.id/api/terima-data-ikan"
            payload = {
                "grade": grade_ikan, 
                "lebar": ukuran_gabungan, 
                "berat": berat_riil
            }
            
            try:
                response = requests.post(url_api, json=payload, timeout=8)
                if response.status_code == 200:
                    print(f"-> [API SUKSES] Web: {response.json().get('pesan')}")
                else:
                    print(f"-> [API GAGAL] Code: {response.status_code}")
            except Exception as e:
                print(f"-> [API ERROR] Gagal kirim data: {e}")

            print("-> Jalur bersih, siap menunggu objek berikutnya...\n")
            sleep(1.5)
            
        cv2.imshow("Monitoring Citra", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): 
            break
        sleep(0.05)

except KeyboardInterrupt:
    print("\nSistem dimatikan.")
    servo_360.detach()
    relay.off()
    cap.release()
    cv2.destroyAllWindows()