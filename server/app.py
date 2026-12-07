from flask import Flask, request, jsonify, render_template
from collections import deque
from threading import Lock
from time import time
import re

app = Flask(__name__)
riwayat = deque(maxlen=60)
kunci = Lock()  # Melindungi akses riwayat HTTP GET/POST di server, bukan Queue ESP32.
sesi_aktif = None
sesi_lama = set()

@app.get('/')
def index():
    return render_template('komunikasi.html' if request.args.get('halaman') == 'freertos' else 'index.html')

@app.get('/komunikasi')
def komunikasi():
    return render_template('komunikasi.html')

@app.post('/api/data')
def terima():
    global sesi_aktif
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='JSON tidak valid'), 400
    adc = data.get('adc')
    if type(adc) is not int or not 0 <= adc <= 4095:
        return jsonify(error='ADC tidak valid'), 400
    if adc < 1400:
        status, sudut, led = 'NORMAL', 0, 'HIJAU'
    elif adc < 2800:
        status, sudut, led = 'WASPADA', 45, 'KUNING'
    else:
        status, sudut, led = 'BAHAYA', 90, 'MERAH'
    if (data.get('status') != status or type(data.get('target_servo')) is not int
            or data['target_servo'] != sudut or data.get('led_terakhir') != led):
        return jsonify(error='Status, sudut, atau LED tidak konsisten'), 400
    sesi, nomor, queue = (data.get(k) for k in ('sesi', 'nomor', 'queue'))
    if (not isinstance(sesi, str) or not re.fullmatch(r'[0-9a-f]{16}', sesi)
            or type(nomor) is not int or not 1 <= nomor <= 4294967295
            or not isinstance(queue, list)
            or len(queue) != 2 or any(type(n) is not int or n not in (0, 1) for n in queue)):
        return jsonify(error='Metadata Queue tidak valid'), 400
    with kunci:
        # Satu ESP32; sesi baru berarti restart. Tolak sesi lama yang telah dikenal.
        if sesi in sesi_lama:
            return jsonify(ok=True, tersimpan=False, alasan='sesi lama'), 200
        if sesi != sesi_aktif:
            if sesi_aktif is not None:
                sesi_lama.add(sesi_aktif)
            sesi_aktif = sesi
            riwayat.clear()
        if riwayat and nomor <= riwayat[-1]['nomor']:
            return jsonify(ok=True, tersimpan=False, alasan='nomor lama atau duplikat'), 200
        riwayat.append({'adc': adc, 'status': status, 'target_servo': sudut,
                        'led_terakhir': led, 'waktu': time(), 'queue': queue,
                        'sesi': sesi, 'nomor': nomor})
    return jsonify(ok=True, tersimpan=True), 201

@app.get('/api/data')
def baca():
    with kunci:
        data = list(riwayat)
    if not data:
        return jsonify(terbaru=None, riwayat=[], rata_adc=None)
    terbaru = data[-1].copy()
    terbaru['persen'] = round(terbaru['adc'] / 4095 * 100, 1)
    terbaru['umur_detik'] = round(time() - terbaru['waktu'], 1)
    rata = round(sum(x['adc'] for x in data) / len(data), 1)
    return jsonify(terbaru=terbaru, riwayat=data, rata_adc=rata)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)
