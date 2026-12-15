import asyncio
import os
import tempfile
import time
import unittest
import server


class TestMiniRedis(unittest.TestCase):
    def setUp(self):
        # 每個測試開始前，把資料庫清空，避免互相干擾
        server.store.clear()
        server.expires.clear()

    def run_cmd(self, *args):
        return server.execute(list(args))

    def test_ping(self):
        self.assertEqual(self.run_cmd("PING"), b"+PONG\r\n")

    def test_set_and_get(self):
        self.assertEqual(self.run_cmd("SET", "name", "sakura"), b"+OK\r\n")
        self.assertEqual(self.run_cmd("GET", "name"), b"$6\r\nsakura\r\n")
        self.assertEqual(self.run_cmd("GET", "missing"), b"$-1\r\n")

    def test_del(self):
        self.run_cmd("SET", "a", "1")
        self.assertEqual(self.run_cmd("DEL", "a", "b"), b":1\r\n")
        self.assertEqual(self.run_cmd("GET", "a"), b"$-1\r\n")

    def test_px_expiry(self):
        self.run_cmd("SET", "temp", "hi", "PX", "50")
        time.sleep(0.06)
        self.assertEqual(self.run_cmd("GET", "temp"), b"$-1\r\n")

    def test_expire_and_ttl(self):
        self.assertEqual(self.run_cmd("TTL", "a"), b":-2\r\n")
        self.run_cmd("SET", "a", "1")
        self.assertEqual(self.run_cmd("TTL", "a"), b":-1\r\n")
        self.assertEqual(self.run_cmd("EXPIRE", "a", "10"), b":1\r\n")
        self.assertEqual(self.run_cmd("TTL", "a"), b":10\r\n")

    def test_incr(self):
        self.assertEqual(self.run_cmd("INCR", "n"), b":1\r\n")
        self.assertEqual(self.run_cmd("INCR", "n"), b":2\r\n")
        self.run_cmd("SET", "text", "abc")
        self.assertTrue(self.run_cmd("INCR", "text").startswith(b"-ERR"))

    def test_lists(self):
        self.assertEqual(self.run_cmd("RPUSH", "l", "a", "b"), b":2\r\n")
        self.assertEqual(self.run_cmd("LPUSH", "l", "z"), b":3\r\n")
        self.assertEqual(
            self.run_cmd("LRANGE", "l", "0", "-1"),
            b"*3\r\n$1\r\nz\r\n$1\r\na\r\n$1\r\nb\r\n",
        )

    def test_wrong_type(self):
        self.run_cmd("RPUSH", "l", "a")
        self.assertTrue(self.run_cmd("GET", "l").startswith(b"-WRONGTYPE"))

    def test_aof_replay(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_path = server.AOF_FILE
            server.AOF_FILE = os.path.join(tmpdir, "test.aof")
            try:
                server.aof = open(server.AOF_FILE, "ab")
                self.run_cmd("SET", "hero", "sakura")
                server.log_write(["SET", "hero", "sakura"])
                self.run_cmd("INCR", "score")
                server.log_write(["INCR", "score"])
                server.aof.close()

                # 模擬重啟：清空記憶體後重播 AOF
                server.store.clear()
                server.expires.clear()
                asyncio.run(server.load_aof())

                self.assertEqual(self.run_cmd("GET", "hero"), b"$6\r\nsakura\r\n")
                self.assertEqual(self.run_cmd("GET", "score"), b"$1\r\n1\r\n")
            finally:
                server.AOF_FILE = old_path
    def test_exists(self):
        self.run_cmd("SET", "a", "1")
        self.assertEqual(self.run_cmd("EXISTS", "a"), b":1\r\n")
        self.assertEqual(self.run_cmd("EXISTS", "nokey"), b":0\r\n")
        self.assertEqual(self.run_cmd("EXISTS", "a", "nokey"), b":1\r\n")
        self.assertEqual(self.run_cmd("EXISTS", "a", "a"), b":2\r\n")

        self.run_cmd("SET", "temp", "hi", "PX", "50")
        time.sleep(0.06)
        self.assertEqual(self.run_cmd("EXISTS", "temp"), b":0\r\n")


if __name__ == "__main__":
    unittest.main()
