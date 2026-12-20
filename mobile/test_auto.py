import base64
import contextlib
import hmac
from http.client import HTTPConnection, HTTPSConnection
import json
from pathlib import Path
import ssl
import tempfile
import time
import unittest
from unittest.mock import patch

import auto_bridge
import bridge
import internet


class AutoTests(unittest.TestCase):
    def test_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            identity = Path(tmp)/"private"/"pair.json"
            def start():
                with bridge.server("127.0.0.1",0,identity=identity) as lan:
                    lan.batch.close()
                    return lan.pin,lan.token
            first=start()
            self.assertEqual(first,start())
            identity.unlink()
            self.assertNotEqual(first,start())

    def test_shared_upload_and_download(self):
        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory())
            stack.enter_context(patch.object(bridge,"ROOT",Path(tmp)))
            lan=bridge.server("127.0.0.1",0)
            web=internet.origin(lan.batch)
            auto_bridge.bind_pair(lan,web)
            stack.callback(lan.batch.close)
            auto_bridge.listen(stack,lan)
            auto_bridge.listen(stack,web)
            lan.web="sample.trycloudflare.com "+web.token
            self.assertEqual(auto_bridge.pairing_code(lan).split(),
                             ["AUTO","127.0.0.1",lan.pin,lan.token,"sample.trycloudflare.com",web.token])

            def request(server,path,block=None,token=None,expected=200):
                if server==lan:
                    c=HTTPSConnection(*server.server_address,context=ssl._create_unverified_context(),timeout=10)
                    c.connect()
                    import hashlib
                    self.assertEqual(hashlib.sha256(c.sock.getpeercert(True)).hexdigest()[:32],lan.pin)
                else:
                    c=HTTPConnection(*server.server_address,timeout=10)
                headers={"X-Options":base64.b64encode(b'{"name":"switch.mp4"}')}
                if token!="":
                    headers["Authorization"]="Bearer "+(server.token if token is None else token)
                try:
                    c.request("POST" if block else "GET",path,block,headers)
                    r=c.getresponse()
                    data=r.read()
                    self.assertEqual(r.status,expected)
                    return data
                finally:
                    c.close()
            self.assertEqual(json.loads(request(lan,"/auto"))["web"],lan.web)
            self.assertEqual(json.loads(request(web,"/auto"))["web"],"")
            request(web,"/status",token=lan.token,expected=403)
            request(lan,"/auto",token=web.token,expected=403)
            challenge="/verify/"+"a"*32
            self.assertEqual(base64.b64decode(json.loads(request(web,challenge,token=""))["proof"]),
                             hmac.digest(web.token.encode(),challenge.encode(),"sha256"))
            body=b"0000ftyp"+bytes(bridge.CHUNK*2)
            path="/chunks/"+"a"*32+"/{}/"+str(len(body))
            stack.enter_context(patch.object(bridge.Studio,"process",lambda s:[s.folder/"source.mp4"]))
            for server,offset in [(lan,0),(web,0),(web,bridge.CHUNK),(lan,2*bridge.CHUNK),(web,2*bridge.CHUNK)]:
                state=json.loads(request(server,path.format(offset),body[offset:offset+bridge.CHUNK]))
            job=state["job"]
            for _ in range(100):
                if lan.batch.status()["state"]=="done":
                    break
                time.sleep(.02)
            self.assertEqual(len(lan.batch.items),1)
            path="/slice/"+job+"/0/"
            a=request(web,path+"0")
            b=request(lan,path+str(len(a)))
            self.assertEqual(a+b,body)
            request(web,path+str(len(body)),expected=416)


if __name__=="__main__":
    unittest.main()
