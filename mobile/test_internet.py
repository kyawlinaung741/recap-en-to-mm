import base64
from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import bridge
import internet


class InternetTests(unittest.TestCase):
    def test_address(self):
        self.assertEqual(internet.tunnel_host(" | https://recap-abc.trycloudflare.com  |"),"recap-abc.trycloudflare.com")
        for bad in ("https://recap.trycloudflare.com.other", "https://trycloudflare.com", "http://x.trycloudflare.com"):
            self.assertIsNone(internet.tunnel_host(bad))

    def test_origin(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,"ROOT",Path(tmp)), internet.origin() as http:
            self.assertEqual(http.server_address[0],"127.0.0.1")
            threading.Thread(target=http.serve_forever,daemon=True).start()
            def send(method,path,body=None,expected=200,auth=True):
                conn=HTTPConnection(*http.server_address,timeout=8)
                headers={"X-Options":base64.b64encode(b'{"name":"sample.mp4"}')}
                if auth:
                    headers["Authorization"]="Bearer "+http.token
                conn.request(method,path,body,headers)
                r=conn.getresponse()
                data=r.read()
                conn.close()
                self.assertEqual(r.status,expected)
                self.assertIn("no-store",r.getheader("Cache-Control"))
                return data
            try:
                send("GET","/status",expected=403,auth=False)
                send("POST","/upload",b"0000ftyp0000",expected=404)
                a=b"0000ftyp"+bytes(bridge.CHUNK-8)
                b=b"tail"
                path="/chunks/"+"b"*32+"/{}/"+str(len(a)+len(b))
                send("POST",path.format(len(a)),b,400)
                # Authentication is checked before the server reads the upload body.
                send("POST",path.format(0),b"unauthorized",403,False)
                for _ in range(2):
                    self.assertEqual(json.loads(send("POST",path.format(0),a))["next"],len(a))
                send("POST",path.format(0),a[:-1]+b"1",400)
                with patch.object(bridge.Studio,"process",lambda s:[s.folder/"source.mp4"]):
                    job=json.loads(send("POST",path.format(len(a)),b))["job"]
                    self.assertEqual(json.loads(send("POST",path.format(len(a)),b))["job"],job)
                    for _ in range(100):
                        if http.batch.status()["state"]=="done":
                            break
                        time.sleep(.02)
                    self.assertEqual(len(http.batch.items),1)
                    self.assertEqual(send("GET","/files/"+job+"/0"),a+b)
                send("POST",path.format(0).replace("b"*32,"c"*32),a)
                http.transfers.expire(True)
                self.assertFalse(list(Path(tmp).rglob("*.part")))
            finally:
                http.shutdown()
                http.batch.close()


if __name__=="__main__":
    unittest.main()
