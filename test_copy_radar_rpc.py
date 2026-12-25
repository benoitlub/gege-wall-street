import io,json,unittest
from unittest.mock import patch
import copy_radar as radar
class RpcTest(unittest.TestCase):
    def response(self,data):
        return io.BytesIO(json.dumps(data).encode())
    def test_fallback(self):
        with patch("copy_radar.urllib.request.urlopen",side_effect=[OSError("offline"),self.response({"result":[]})]) as call:
            self.assertEqual(radar.rpc("getSignaturesForAddress",[]),[])
            self.assertEqual(call.call_count,2)
            self.assertEqual(call.call_args_list[1].args[0].full_url,radar.RPC_FALLBACK)
    def test_unsupported_no_retry(self):
        with patch("copy_radar.urllib.request.urlopen",return_value=self.response({"error":{"code":-32015}})) as call:
            with self.assertRaisesRegex(RuntimeError,"-32015"):
                radar.rpc("getTransaction",[])
            self.assertEqual(call.call_count,1)
    def test_both_fail_closed(self):
        with patch("copy_radar.urllib.request.urlopen",side_effect=OSError("offline")) as call:
            with self.assertRaises(RuntimeError):
                radar.rpc("getTransaction",[])
            self.assertEqual(call.call_count,2)
