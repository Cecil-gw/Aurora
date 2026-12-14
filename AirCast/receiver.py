import datetime as dt, socket, ssl, tempfile, threading, hashlib, pathlib, struct
import tkinter as tk
from PIL import ImageTk
import av
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec

PORT=38675
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
key=ec.generate_private_key(ec.SECP256R1())
name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'AirCast')])
now=dt.datetime.now(dt.timezone.utc)
cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
      .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(days=1))
      .not_valid_after(now+dt.timedelta(days=30)).sign(key,hashes.SHA256()))
pin=cert.fingerprint(hashes.SHA256()).hex()
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/'cast.pem'
    f.write_bytes(key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption())+cert.public_bytes(ser.Encoding.PEM))
    ctx.load_cert_chain(str(f))

def discover():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind(('',PORT))
        while True:
            data,addr=s.recvfrom(128)
            if data==b'AirCast1':
                s.sendto(('AirCast1 '+pin).encode(),addr)

frame=None
def receive():
    global frame
    with socket.socket() as s:
        s.bind(('',PORT))
        s.listen(2)
        while True:
            raw,_=s.accept()
            try:
                raw.settimeout(8)
                with raw,ctx.wrap_socket(raw,server_side=True) as conn,conn.makefile('rb') as src:
                    decoder=av.CodecContext.create('h264','r')
                    decoder.thread_count=1
                    while True:
                        size,=struct.unpack('>I',src.read(4))
                        if not 0<size<=8388608: break
                        data=src.read(size)
                        if len(data)!=size: break
                        for pkt in decoder.parse(data):
                            for img in decoder.decode(pkt):
                                frame=img.to_image()
            except (OSError,ValueError,struct.error):
                pass
            finally:
                frame=None

if __name__=='__main__':
    root=tk.Tk()
    root.geometry('530x740')
    root.title('轻投屏  ·  双击切换全屏')
    label=tk.Label(root,bg='#102235',fg='#abf1dc',font=('Microsoft YaHei UI',15),pady=20,
        text='轻投屏    /    等待连接\n\n'+pin[:6]+'  '+pin[6:12]+'\n\n手机和电脑连接同一局域网\n打开轻投屏，选择上方编号')
    label.pack(fill='both',expand=True)
    root.bind('<Double-Button-1>',lambda e:root.attributes('-fullscreen',not root.attributes('-fullscreen')))
    root.bind('<Escape>',lambda e:root.attributes('-fullscreen',False))
    def error(args):
        root.after(0,lambda:label.configure(text='接收失败，请检查是否重复打开\n'+str(args.exc_value)))
    threading.excepthook=error
    for fn in discover,receive:
        threading.Thread(target=fn,daemon=True).start()
    last=None
    def draw():
        global last
        im=frame
        w,h=label.winfo_width(),label.winfo_height()
        if (not last or last[0] is not im or last[1:]!=(w,h)):
            last=(im,w,h)
            if im is None:
                label.configure(image='')
            else:
                scale=min(w/im.width,h/im.height)
                label.pic=ImageTk.PhotoImage(im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),2))
                label.configure(image=label.pic,pady=0)
        root.after(16,draw)
    draw()
    root.mainloop()
