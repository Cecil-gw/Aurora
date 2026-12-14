import receiver as r,time,threading,socket,ssl,struct,hashlib,av
from fractions import Fraction
from PIL import Image
for fn in r.discover,r.receive:threading.Thread(target=fn,daemon=True).start()
time.sleep(.3)
addr=('127.0.0.1',r.PORT)
u=socket.socket(2,2);u.settimeout(2);u.sendto(b'AirCast1',addr)
pin=u.recv(128).decode().split()[1]
c=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
c.check_hostname=False;c.verify_mode=ssl.CERT_NONE
s=c.wrap_socket(socket.create_connection(addr))
assert hashlib.sha256(s.getpeercert(True)).hexdigest()==pin
enc=av.CodecContext.create('libx264','w')
enc.width=320;enc.height=240;enc.pix_fmt='yuv420p';enc.time_base=Fraction(1,30);enc.options={'tune':'zerolatency'}
for n in range(12):
 f=av.VideoFrame.from_image(Image.new('RGB',(320,240),'red'));f.pts=n
 for p in enc.encode(f):s.sendall(struct.pack('>I',p.size)+bytes(p))
time.sleep(.5)
assert r.frame and r.frame.getpixel((10,10))[0]>220
print('discovery + TLS + AVC OK')
