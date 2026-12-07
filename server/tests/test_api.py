import unittest
from concurrent.futures import ThreadPoolExecutor
import app as server

class ApiTest(unittest.TestCase):
    def setUp(self):
        with server.kunci:
            server.riwayat.clear()
            server.sesi_lama.clear()
            server.sesi_aktif = None
        self.client = server.app.test_client()

    def payload(self, nomor=1, adc=3500, sesi='0123456789abcdef'):
        status, sudut, led = ('NORMAL',0,'HIJAU') if adc<1400 else ('WASPADA',45,'KUNING') if adc<2800 else ('BAHAYA',90,'MERAH')
        return dict(nomor=nomor,adc=adc,sesi=sesi,status=status,target_servo=sudut,led_terakhir=led,queue=[0,0])

    def test_pages_empty(self):
        for path in ('/', '/komunikasi', '/static/js/dashboard.js', '/static/css/style.css'):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code,200)
        self.assertIsNone(self.client.get('/api/data').json['terbaru'])

    def test_thresholds(self):
        for i,adc in enumerate([0,1399,1400,2799,2800,4095],1):
            p=self.payload(i,adc)
            self.assertEqual(self.client.post('/api/data',json=p).status_code,201)
            t=self.client.get('/api/data').json['terbaru']
            self.assertEqual(t['adc'],adc)
            self.assertEqual(t['target_servo'],p['target_servo'])

    def test_out_of_order_duplicate(self):
        self.assertEqual(self.client.post('/api/data',json=self.payload(3,3500)).status_code,201)
        for n in (2,3):
            r=self.client.post('/api/data',json=self.payload(n,100))
            self.assertEqual(r.status_code,200)
            self.assertFalse(r.json['tersimpan'])
        self.assertEqual(self.client.get('/api/data').json['terbaru']['adc'],3500)

    def test_restart(self):
        self.client.post('/api/data',json=self.payload(100))
        self.assertEqual(self.client.post('/api/data',json=self.payload(1,sesi='fedcba9876543210')).status_code,201)
        self.assertFalse(self.client.post('/api/data',json=self.payload(101)).json['tersimpan'])
        self.assertEqual(len(self.client.get('/api/data').json['riwayat']),1)

    def test_invalid(self):
        for patch in ({'adc':4096},{'status':'NORMAL'},{'queue':[0]},{'queue':[0,2]},{'queue':[False,0]},{'nomor':0},{'target_servo':True},{'sesi':'bad'}):
            p=self.payload();p.update(patch)
            self.assertEqual(self.client.post('/api/data',json=p).status_code,400)

    def test_queue_snapshot(self):
        p=self.payload(); p["queue"]=[1,0]
        self.assertEqual(self.client.post("/api/data",json=p).status_code,201)
        self.assertEqual(self.client.get("/api/data").json["terbaru"]["queue"],[1,0])

    def test_history_limit(self):
        for n in range(1,71): self.client.post('/api/data',json=self.payload(n))
        data=self.client.get('/api/data').json
        self.assertEqual(len(data['riwayat']),60)
        self.assertEqual(data['terbaru']['nomor'],70)

    def test_concurrent_requests(self):
        def send(n):
            with server.app.test_client() as c:
                return c.post('/api/data',json=self.payload(n)).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertTrue(all(code in (200,201) for code in pool.map(send,range(1,41))))
        history=self.client.get('/api/data').json['riwayat']
        numbers=[x['nomor'] for x in history]
        self.assertEqual(numbers,sorted(set(numbers)))
        self.assertEqual(numbers[-1],40)

if __name__=='__main__': unittest.main()
