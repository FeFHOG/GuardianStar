"""Run from the extracted field kit root. Does not send SOS or print tokens."""
from pathlib import Path
import sys,json,time,tomllib,wave
from urllib.request import Request,build_opener,ProxyHandler
from hardware.guardian.common import NoRedirect
base=Path('hardware/guardian')
def cfg(name):
    return tomllib.loads((base/name).read_text('utf8'))
def main(args):
    op=args[0] if args else 'status'
    if op in ('loop','uart','gps'):
        import serial
        with serial.Serial(args[1],int(args[2]) if op=='gps' else 115200,timeout=.25,write_timeout=1) as port:
            if op=='loop':
                port.reset_input_buffer()
                msg=b'GS-Pi5-loop\n'
                port.write(msg)
                if port.readline()!=msg: raise SystemExit('LOOP FAIL')
                print('LOOP OK')
            elif op=='uart':
                from hardware.guardian.uart_bridge import send
                from hardware.guardian.integration_demo import sample
                send(port,'call',sample('visual-degraded'),timeout=2)
                print('UART ACK OK')
            else:
                from hardware.guardian.sensors import nmea_fix
                end=time.monotonic()+30
                count=0
                while time.monotonic()<end:
                    s=port.readline().decode('ascii','ignore').strip()
                    if s.startswith('$'): count+=1
                    if nmea_fix(s):
                        print('GPS FIX OK')
                        return
                raise SystemExit('NO FIX, NMEA lines: '+str(count))
        return
    if op=='mic':
        from maix import audio
        rec=audio.Recorder(sample_rate=16000,channel=1)
        frames=[bytes(rec.record(20)) for _ in range(150)]
        with wave.open('bench.wav','wb') as out:
            out.setparams((1,2,16000,0,'NONE','NONE'))
            out.writeframes(b''.join(frames))
        print('PCM bytes',sum(map(len,frames)))
        return
    if op not in ('status','cam','wav'): raise SystemExit('status | cam | mic | wav | loop PORT | uart PORT | gps PORT BAUD')
    if op=='status':
        e=cfg('settings.toml')['edge']
        url='http://'+e['listen_host']+':'+str(e['listen_port'])
        token=cfg('local.toml').get('cam_token','') if (base/'local.toml').exists() else ''
    else:
        c=cfg('cam.local.toml')
        url,token=c['edge_url'].rstrip('/'),c['cam_token']
    def call(path,body=None):
        headers={'Authorization':'Bearer '+token} if token else {}
        if body: headers['Content-Type']='audio/wav'
        req=Request(url+path,body,headers)
        with build_opener(ProxyHandler({}),NoRedirect).open(req,timeout=80 if body else 5) as res:
            return json.load(res)
    if op=='wav':
        data=Path('bench.wav').read_bytes()
        if len(data)>1500000: raise SystemExit('WAV too long')
        print('audio status',call('/v1/audio',data).get('status'))
        return
    nav=call('/v1/navigation/context')
    vis=call('/v1/obstacles/status').get('visual') or {}
    print('HTTP OK',nav['contract_version'],'busy',nav['safety_busy'],'GPS',bool(nav.get('position')))
    print('compass',nav.get('compass'),'visual',vis.get('state'),vis.get('timestamp_ms'))
if __name__=='__main__': main(sys.argv[1:])
