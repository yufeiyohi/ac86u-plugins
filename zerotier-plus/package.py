"""Package exactly the reviewed files, not a working tree. Requires Python 3 + Pillow."""
import gzip
from hashlib import sha256
import io
from pathlib import Path
import sys
import tarfile
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ZT = HERE.parent/'zerotier'


def icon():
    canvas = Image.new('RGBA',(256,256))
    pen = ImageDraw.Draw(canvas)
    pen.rounded_rectangle((2,2,253,253),52,'#152d3a',outline='#478188',width=4)
    points = [(55,80),(162,52),(100,190),(202,164)]
    pen.line([points[0],points[1],points[2],points[3]],'#74ead2',width=11)
    for x,y in points:
        pen.ellipse((x-17,y-17,x+17,y+17),'#152d3a','#74ead2',8)
    pen.line([(196,78),(196,128)],'#ffffff',10)
    pen.line([(171,103),(221,103)],'#ffffff',10)
    buf=io.BytesIO()
    canvas.resize((120,120),Image.Resampling.LANCZOS).save(buf,format='PNG')
    return buf.getvalue()


def build(binary, dest):
    core=binary.read_bytes()
    digest=sha256(core).hexdigest()
    if digest!=(ZT/'SHA256SUMS').read_text().split()[0]:
        raise SystemExit('R2 SHA256 mismatch')
    ctl=(HERE/'build/ctl').read_bytes()
    if ctl[:6]!=b'\x7fELF\x02\x01' or ctl[18:20]!=b'\xb7\0':
        raise SystemExit('expected ARM64 controller')
    web=(HERE/'webs/Module_ztplus.asp').read_bytes()
    install=((HERE/'install.sh').read_text().replace('@CORE@',digest)
             .replace('@CTL@',sha256(ctl).hexdigest()).replace('@WEB@',sha256(web).hexdigest())
             .replace('@VERSION@',(HERE/'version').read_text().strip()))
    entries={
        '.valid': b'hnd\n', 'version':(HERE/'version').read_bytes(),
        'install.sh':install.encode(), 'uninstall.sh':(HERE/'uninstall.sh').read_bytes(),
        'app/ztplus-one':core,'app/core.sum':(digest+'\n').encode(),'app/ctl':ctl,
        'app/firewall.sh':(HERE/'firewall.sh').read_bytes(),
        'scripts/ztplus_config':(HERE/'ztplus_config').read_bytes(),
        'webs/Module_ztplus.asp':web,
        'res/icon-ztplus.png':icon(),
        'source/loopback.patch':(ZT/'loopback.patch').read_bytes(),
        'source/build.sh':(ZT/'build.sh').read_bytes(),
        'source/ZeroTier.md':(ZT/'README.md').read_bytes(),
    }
    for hook in ['S97ztplus.sh','N97ztplus.sh']:
        entries['init.d/'+hook]=(HERE/hook).read_bytes()
    for name in ('GCC-COPYING.RUNTIME','GCC-COPYING3','LICENSE-MPL.txt','LICENSE.txt',
                 'cpp-httplib-LICENSE','ext-http-parser-LICENSE-MIT','ext-libnatpmp-LICENSE',
                 'ext-miniupnpc-LICENSE','ext-nlohmann-LICENSE.MIT','ext-prometheus-cpp-lite-1.0-LICENSE',
                 'musl-COPYRIGHT'):
        entries['licenses/'+name]=(ZT/'licenses'/name).read_bytes()
    with dest.open('xb') as fp, gzip.GzipFile(filename='',mode='wb',fileobj=fp,mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode='w',format=tarfile.USTAR_FORMAT) as tar:
            for name,data in sorted(entries.items()):
                member=tarfile.TarInfo('ztplus/'+name)
                member.mode=0o755 if name.endswith('.sh') or name in ('scripts/ztplus_config','app/ctl','app/ztplus-one') else 0o644
                member.size=len(data)
                tar.addfile(member,io.BytesIO(data))
    print(sha256(dest.read_bytes()).hexdigest(),dest)


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
