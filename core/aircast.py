import datetime as dt, socket, ssl, tempfile, threading, pathlib, struct
from PySide6.QtGui import QImage
import av
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec

PORT=38675


class Receiver:
    def __init__(self):
        self.status = "等待手机连接"
        self.frame = None
        self.client = None
        self.stopped = threading.Event()
        self.ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        key=ec.generate_private_key(ec.SECP256R1())
        name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'AirCast')])
        now=dt.datetime.now(dt.timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(days=1))
              .not_valid_after(now+dt.timedelta(days=30)).sign(key,hashes.SHA256()))
        self.pin=cert.fingerprint(hashes.SHA256()).hex()
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/'cast.pem'
            f.write_bytes(key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption())+cert.public_bytes(ser.Encoding.PEM))
            self.ctx.load_cert_chain(str(f))


    def start(self):
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.tcp = socket.socket()
        try:
            for sock in (self.udp, self.tcp):
                sock.bind(("", PORT))
            self.tcp.listen(1)
            for target in (self.discover, self.receive):
                threading.Thread(target=target, daemon=True).start()
        except Exception:
            self.stop()
            raise

    def stop(self):
        self.stopped.set()
        self.udp.close()
        self.tcp.close()
        conn = self.client
        if conn:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.frame = None

    def discover(self):
        while not self.stopped.is_set():
            try:
                data, addr = self.udp.recvfrom(128)
                if data == b"AirCast1":
                    self.udp.sendto(("AirCast1 " + self.pin).encode(), addr)
            except OSError:
                if self.stopped.is_set():
                    return

    def receive(self):
        while not self.stopped.is_set():
            try:
                raw, _ = self.tcp.accept()
                with raw, self.ctx.wrap_socket(raw, server_side=True, do_handshake_on_connect=False) as conn:
                    self.client = conn
                    self.status = "手机已连接，等待画面"
                    if self.stopped.is_set():
                        return
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    conn.settimeout(15)
                    conn.do_handshake()
                    with conn.makefile("rb") as src:
                        self.decode(src)
            except (OSError, ValueError, struct.error, EOFError, av.error.FFmpegError):
                self.status = "连接中断，请在手机重新选择此电脑"
                continue
            finally:
                self.client = None
                self.frame = None

    @staticmethod
    def read_exact(src, size):
        data = bytearray()
        while len(data) < size:
            chunk = src.read(size-len(data))
            if not chunk:
                raise EOFError("手机已断开")
            data.extend(chunk)
        return bytes(data)

    def decode(self, src):
        decoder = av.CodecContext.create("h264", "r")
        decoder.thread_count = 1
        while not self.stopped.is_set():
            size, = struct.unpack(">I", self.read_exact(src, 4))
            if not 0 < size <= 8388608:
                return
            data = self.read_exact(src, size)
            if len(data) != size:
                return
            for packet in decoder.parse(data):
                for img in decoder.decode(packet):
                    rgb = img.reformat(format="rgb24")
                    plane = rgb.planes[0]
                    self.frame = QImage(bytes(plane), rgb.width, rgb.height,
                                        plane.line_size, QImage.Format_RGB888).copy()
