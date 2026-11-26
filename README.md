# Sistem Konveyor Penyortiran Ikan Otomatis (Edge-AI & IoT)

Sistem otomasi pemilahan mutu ikan mujair secara *real-time* menggunakan visi komputer (*Computer Vision*) dan sensor berat yang terintegrasi dengan *dashboard* pemantauan berbasis web.

## Arsitektur & Komponen Utama
* **Edge-AI & Vision:** Raspberry Pi 5 menjalankan model deteksi objek **YOLOv8n** (`OpenCV` & `Python`) untuk mengklasifikasikan kondisi fisik/mutu ikan di atas konveyor.
* **Sensor & Aktuator:** Sensor inframerah (IR) sebagai pemicu deteksi, **Arduino Uno** dengan modul **Load Cell HX711** untuk penimbangan berat, serta **aktuator motor servo** untuk mengarahkan hasil sortir secara otomatis.
* **Integrasi Web Dashboard:** Mengirimkan data hasil klasifikasi dan berat secara *real-time* melalui **RESTful API** ke aplikasi backend **Laravel 10 & Filament** (`wahyuadminmujaer.my.id`).

## Daftar File
* `Conveyor_Sistem_Fix.py` — Skrip utama pada Raspberry Pi 5 untuk pembacaan kamera, inferensi model YOLOv8, komunikasi serial dengan Arduino, pengendalian servo, dan pengiriman data ke API server.
