"""Kết nối TCP tới mod BalatroBot đang chạy trong game."""
import json
import socket
import time


class GameClient:
    def __init__(self, host="127.0.0.1", port=12346):
        self.addr = (host, port)
        self.sock = None
        self.buf = b""

    def connect(self, retry_seconds=60):
        deadline = time.time() + retry_seconds
        while True:
            try:
                self.sock = socket.create_connection(self.addr, timeout=5)
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.buf = b""
                return
            except OSError:
                if time.time() > deadline:
                    raise ConnectionError(
                        f"Không kết nối được tới game ở {self.addr[0]}:{self.addr[1]}. "
                        "Hãy mở Balatro (đã cài Lovely + mod BalatroBot) trước."
                    )
                time.sleep(1)

    def send(self, command: str) -> dict:
        """Gửi một dòng lệnh, trả về câu trả lời JSON."""
        self.sock.sendall(command.encode() + b"\n")
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Game đã đóng kết nối")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    def state(self) -> dict:
        return self.send("state")

    def wait_ready(self, timeout=120, poll=0.05) -> dict:
        """Chờ tới khi game dừng lại chờ người chơi bấm nút."""
        deadline = time.time() + timeout
        while True:
            s = self.state()
            if s.get("ready"):
                return s
            if time.time() > deadline:
                raise TimeoutError(f"Game không sẵn sàng sau {timeout}s (state={s.get('state')})")
            time.sleep(poll)

    def act(self, command: str) -> bool:
        r = self.send(command)
        if not r.get("ok"):
            print(f"  ! lệnh '{command}' bị từ chối: {r.get('error')}")
        return bool(r.get("ok"))
